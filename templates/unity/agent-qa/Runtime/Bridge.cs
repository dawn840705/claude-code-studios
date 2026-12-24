using System;
using System.Collections.Generic;
using System.Globalization;
using System.Reflection;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
#if AGENT_QA_INPUT_SYSTEM && ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
#endif

namespace AgentQa
{
    /// One step of a test, as the agent sends it and as a saved replay stores it.
    /// The agent acts ONLY through steps, so a successful run is already a replay.
    [Serializable]
    public class Step
    {
        public string run;        // run id; with `id` it makes a retried command idempotent
        public int id;
        public string @do;        // snapshot | click | press | call | expect | wait_until | checkpoint
        public string target;     // hierarchy path, e.g. "Canvas/Shop/BuyBtn"
        public string text;       // expected text (expect / wait_until), expected return value (call)
        public string match;      // "equals" (default) | "contains"
        public bool absent;       // expect the target NOT to be active in the scene
        public string state;      // expect: "interactable" | "not_interactable"
        public float timeout_s;   // wait_until only; the caller does the waiting
        public string path;       // checkpoint: screenshot file path
        public string name;       // checkpoint label
        public string key;        // press: Input System Key names, "+" for a chord, e.g. "space", "leftCtrl+s"
        public float hold_s;      // press: seconds held down (default 0.1, max 5)
        public string component;  // call: component type on `target`, or the full type name of a static method
        public string method;     // call: a method marked [AgentQa.Callable]
        public string[] args;     // call: arguments as strings, converted to the parameter types
    }

    [Serializable]
    public class Element
    {
        public string path;
        public string type;
        public string text;
        public bool interactable;
        public int x, y, w, h;    // screen rect, origin bottom-left
    }

    [Serializable]
    public class Result
    {
        public string sentinel = Bridge.Sentinel;
        public string run;
        public int id;
        public string status;     // pass | fail | pending | error
        public string detail;
        public string scene;
        public int frame;
        public bool playing;
        public string project;    // project root of the editor that answered
        public Element[] elements = new Element[0];
    }

    [Serializable]
    public class Macro
    {
        public string tc;
        public string scene;
        public Step[] steps;
    }

    public static class Bridge
    {
        public const string Sentinel = "__AGENT_QA_OK__";
        public const int MaxElements = 60;
        const int CacheSize = 64;

        static readonly Dictionary<string, string> Cache = new Dictionary<string, string>();
        static readonly Queue<string> CacheOrder = new Queue<string>();
        static Type _tmpText;
        static bool _tmpLooked;

        /// The single entry point. JSON in, JSON out; never throws.
        public static string Handle(string json)
        {
            Step step;
            try { step = JsonUtility.FromJson<Step>(json); }
            catch (Exception e) { return JsonUtility.ToJson(Make(null, "error", "bad json: " + e.Message)); }
            if (step == null) return JsonUtility.ToJson(Make(null, "error", "empty step"));

            // A timed-out transport may resend the same command; never click twice.
            // The key is the whole request, so the same id with a different command runs.
            string key = string.IsNullOrEmpty(step.run) || step.id <= 0 ? null : json;
            if (key != null && Cache.TryGetValue(key, out var cached)) return cached;

            var result = Execute(step);
            string output = JsonUtility.ToJson(result);
            // Never cache "pending": a resent wait_until must look again.
            if (key != null && result.status != "pending") Remember(key, output);
            return output;
        }

        public static Result Execute(Step s)
        {
            try
            {
                switch (s.@do)
                {
                    case "snapshot": return Snapshot(s);
                    case "click": return Click(s);
                    case "press": return Press(s);
                    case "call": return Call(s);
                    case "expect": return Expect(s, "fail");
                    case "wait_until": return Expect(s, "pending");
                    case "checkpoint": return Checkpoint(s);
                    default: return Make(s, "error", "unknown verb '" + s.@do + "'");
                }
            }
            catch (Exception e)
            {
                return Make(s, "error", e.GetType().Name + ": " + e.Message);
            }
        }

        static Result Snapshot(Step s)
        {
            var r = Make(s, "pass", null);
            var list = new List<Element>();
            foreach (var rt in UnityEngine.Object.FindObjectsByType<RectTransform>(FindObjectsInactive.Exclude, FindObjectsSortMode.None))
            {
                var go = rt.gameObject;
                var sel = go.GetComponent<Selectable>();
                string text = OwnText(go);
                if (sel == null && text == null) continue;
                // A button's label is reported on the button itself, not twice.
                if (sel == null && go.transform.parent != null && go.transform.parent.GetComponentInParent<Selectable>() != null) continue;
                if (sel != null && text == null) text = TextOf(go);
                var e = new Element { path = PathOf(go.transform), type = sel != null ? sel.GetType().Name : "Text", text = text, interactable = sel != null && sel.IsInteractable() };
                if (ScreenRect(rt, out var rect)) { e.x = (int)rect.x; e.y = (int)rect.y; e.w = (int)rect.width; e.h = (int)rect.height; }
                list.Add(e);
            }
            // Stable order keeps two snapshots diffable.
            list.Sort((a, b) => string.CompareOrdinal(a.path, b.path));
            if (list.Count > MaxElements)
            {
                r.detail = "truncated " + list.Count + " -> " + MaxElements;
                list.RemoveRange(MaxElements, list.Count - MaxElements);
            }
            r.elements = list.ToArray();
            return r;
        }

        static Result Click(Step s)
        {
            var go = Find(s.target, out var findError);
            if (go == null) return Make(s, "fail", findError);
            var sel = go.GetComponent<Selectable>();
            if (sel != null && !sel.IsInteractable()) return Make(s, "fail", "not_interactable: " + s.target);

            var es = EventSystem.current;
            if (es == null) return Make(s, "error", "no EventSystem in the scene");
            var rt = go.transform as RectTransform;
            if (rt == null || !ScreenRect(rt, out var rect))
                return Make(s, "error", "click supports UI (RectTransform under a Canvas) only: " + s.target);

            // Raycast at the centre like a real pointer would: a covered button is a bug.
            var ped = new PointerEventData(es) { position = rect.center, button = PointerEventData.InputButton.Left, clickCount = 1 };
            var hits = new List<RaycastResult>();
            es.RaycastAll(ped, hits);
            if (hits.Count == 0) return Make(s, "fail", "nothing under the pointer at " + rect.center + " (no GraphicRaycaster, or raycastTarget off)");
            var top = hits[0].gameObject;
            if (top != go && !top.transform.IsChildOf(go.transform))
                return Make(s, "fail", "occluded_by: " + PathOf(top.transform));

            ped.pointerCurrentRaycast = hits[0];
            ped.pointerPressRaycast = hits[0];
            var downHandler = ExecuteEvents.ExecuteHierarchy(top, ped, ExecuteEvents.pointerDownHandler);
            var clickHandler = ExecuteEvents.GetEventHandler<IPointerClickHandler>(top);
            ped.pointerPress = clickHandler != null ? clickHandler : downHandler;
            ped.rawPointerPress = top;
            ExecuteEvents.Execute(ped.pointerPress, ped, ExecuteEvents.pointerUpHandler);
            if (clickHandler == null) return Make(s, "fail", "no click handler on " + s.target);
            ExecuteEvents.Execute(clickHandler, ped, ExecuteEvents.pointerClickHandler);
            return Make(s, "pass", "clicked " + PathOf(clickHandler.transform));
        }

        /// expect fails now; wait_until answers "pending" and the caller polls until its timeout.
        static Result Expect(Step s, string unmet)
        {
            if (s.match != null && s.match != "equals" && s.match != "contains")
                return Make(s, "error", "match must be equals or contains, got '" + s.match + "'");
            if (s.state != null && s.state != "interactable" && s.state != "not_interactable")
                return Make(s, "error", "state must be interactable or not_interactable, got '" + s.state + "'");

            var go = Find(s.target, out var findError);
            if (s.absent)
            {
                if (go != null) return Make(s, unmet, "still present: " + s.target);
                // A typo in the path would make "absent" pass vacuously; the parent must exist.
                int cut = s.target.LastIndexOf('/');
                if (cut > 0 && GameObject.Find(s.target.Substring(0, cut)) == null)
                    return Make(s, "fail", "parent not_found (typo?): " + s.target.Substring(0, cut));
                return Make(s, "pass", "absent: " + s.target);
            }
            if (go == null) return Make(s, unmet, findError);

            if (s.state != null)
            {
                var sel = go.GetComponent<Selectable>();
                if (sel == null) return Make(s, "fail", "no Selectable on " + s.target);
                bool want = s.state == "interactable";
                if (sel.IsInteractable() != want) return Make(s, unmet, s.target + " interactable=" + sel.IsInteractable());
                if (s.text == null) return Make(s, "pass", s.target + " " + s.state);
            }
            if (s.text == null) return Make(s, "pass", "present: " + s.target);

            string actual = TextOf(go);
            bool ok = actual != null && (s.match == "contains" ? actual.Contains(s.text) : actual == s.text);
            return Make(s, ok ? "pass" : unmet, "text='" + actual + "' expected " + (s.match == "contains" ? "contains" : "equals") + " '" + s.text + "'");
        }

        public const float DefaultHoldSeconds = 0.1f;
        public const float MaxHoldSeconds = 5f;

        /// Presses keys on the keyboard the game already listens to, then releases them
        /// after hold_s. Asynchronous like a real key: the answer means "pressed", and the
        /// effect is checked by a later expect / wait_until.
        static Result Press(Step s)
        {
            if (string.IsNullOrEmpty(s.key)) return Make(s, "error", "press needs key");
            if (s.hold_s < 0 || s.hold_s > MaxHoldSeconds) return Make(s, "error", "hold_s must be in [0, " + MaxHoldSeconds + "]");
#if AGENT_QA_INPUT_SYSTEM && ENABLE_INPUT_SYSTEM
            var keys = new List<Key>();
            foreach (var part in s.key.Split('+'))
            {
                // Enum.TryParse also accepts numbers ("1" = Space); only names are the contract.
                if (part.Length == 0 || char.IsDigit(part[0]) || part[0] == '-' || !Enum.TryParse(part, true, out Key k) || k == Key.None || !Enum.IsDefined(typeof(Key), k))
                    return Make(s, "error", "unknown key '" + part + "' (UnityEngine.InputSystem.Key names, e.g. space, enter, leftArrow, a, digit1)");
                keys.Add(k);
            }

            string focus = FocusGameView();
            if (focus != null) return Make(s, "error", focus);

            var kb = KeyInjector.Target();
            if (!kb.enabled) return Make(s, "error", "keyboard " + kb.name + " is disabled (Application in background? InputSettings.backgroundBehavior)");
            KeyInjector.Hold(kb, keys.ToArray(), s.hold_s > 0 ? s.hold_s : DefaultHoldSeconds);
            return Make(s, "pass", "pressed " + s.key + " on " + kb.name + " for " + (s.hold_s > 0 ? s.hold_s : DefaultHoldSeconds) + "s");
#else
            return Make(s, "error", "press needs the Input System package with Active Input Handling = Input System Package (New) or Both; the legacy Input Manager cannot be driven");
#endif
        }

        /// In the Editor, input reaches the game only while the Game view has focus
        /// (spike 2026-11-27: with the Scene view focused, keys were silently dropped).
        /// Returns null when input will arrive, else why it will not.
        static string FocusGameView()
        {
#if UNITY_EDITOR
            if (Application.isBatchMode) return null; // no windows; nothing to focus
            var gameView = Type.GetType("UnityEditor.GameView,UnityEditor");
            if (gameView == null) return "cannot find UnityEditor.GameView to focus";
            UnityEditor.EditorWindow.FocusWindowIfItsOpen(gameView);
            var focused = UnityEditor.EditorWindow.focusedWindow;
            if (focused == null || focused.GetType() != gameView)
                return "Game view is not focused (" + (focused != null ? focused.GetType().Name : "none") + " is) — keys would be dropped; open the Game view";
#endif
            return null;
        }

#if AGENT_QA_INPUT_SYSTEM && ENABLE_INPUT_SYSTEM
        /// Owns the injected key state between the press and its release.
        static class KeyInjector
        {
            const string VirtualName = "AgentQA";
            static Keyboard _held;
            static float _releaseAt;
            static int _pressFrame;
            static bool _hooked;

            /// The keyboard the game is already paired with (PlayerInput keeps working);
            /// a virtual one only when there is none, e.g. a batchmode test run.
            public static Keyboard Target()
            {
                if (UnityEngine.InputSystem.Keyboard.current != null) return UnityEngine.InputSystem.Keyboard.current;
                // GetDevice<T>(string) matches a usage, not a name — search by name.
                foreach (var d in InputSystem.devices)
                    if (d is Keyboard k && d.name == VirtualName) return k;
                return InputSystem.AddDevice<Keyboard>(VirtualName);
            }

            public static void Hold(Keyboard kb, Key[] keys, float seconds)
            {
                if (_held != null) Release(); // a new press never stacks on an unreleased one
                InputSystem.QueueStateEvent(kb, new KeyboardState(keys));
                _held = kb;
                _releaseAt = Time.realtimeSinceStartup + seconds;
                _pressFrame = Time.frameCount;
                if (!_hooked) { InputSystem.onAfterUpdate += Tick; _hooked = true; }
            }

            // Release only after the game has had a frame with the key down,
            // so wasPressedThisFrame and Button actions see it even with a tiny hold.
            static void Tick()
            {
                if (_held != null && Time.frameCount > _pressFrame + 1 && Time.realtimeSinceStartup >= _releaseAt) Release();
            }

            static void Release()
            {
                if (_held.added) InputSystem.QueueStateEvent(_held, new KeyboardState());
                _held = null;
            }
        }
#endif

        /// Calls a game method marked [AgentQa.Callable] — the only game code a step can run.
        /// With `text`, the return value is checked like an expect; a game exception is a fail.
        static Result Call(Step s)
        {
            if (string.IsNullOrEmpty(s.method)) return Make(s, "error", "call needs method");
            if (string.IsNullOrEmpty(s.component)) return Make(s, "error", "call needs component");
            if (s.match != null && s.match != "equals" && s.match != "contains")
                return Make(s, "error", "match must be equals or contains, got '" + s.match + "'");
            var args = s.args ?? new string[0];

            object instance = null;
            Type type;
            bool isStatic = string.IsNullOrEmpty(s.target);
            if (isStatic)
            {
                type = FindType(s.component);
                if (type == null) return Make(s, "error", "type not found: " + s.component + " (static call needs the full type name)");
            }
            else
            {
                var go = Find(s.target, out var findError);
                if (go == null) return Make(s, "fail", findError);
                Component comp = null;
                foreach (var c in go.GetComponents<Component>())
                    if (c != null && (c.GetType().Name == s.component || c.GetType().FullName == s.component)) { comp = c; break; }
                if (comp == null) return Make(s, "error", "no component " + s.component + " on " + s.target);
                instance = comp;
                type = comp.GetType();
            }

            var flags = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.FlattenHierarchy | (isStatic ? BindingFlags.Static : BindingFlags.Instance);
            MethodInfo method = null;
            int candidates = 0;
            foreach (var m in type.GetMethods(flags))
            {
                if (m.Name != s.method || !m.IsDefined(typeof(CallableAttribute), true)) continue;
                candidates++;
                if (m.GetParameters().Length != args.Length) continue;
                if (method != null) return Make(s, "error", "ambiguous: several [Callable] " + s.method + " take " + args.Length + " argument(s)");
                method = m;
            }
            if (method == null)
                return Make(s, "error", candidates == 0
                    ? "no [AgentQa.Callable] " + (isStatic ? "static " : "") + "method " + s.method + " on " + type.FullName
                    : s.method + " does not take " + args.Length + " argument(s)");

            var ps = method.GetParameters();
            var values = new object[ps.Length];
            for (int i = 0; i < ps.Length; i++)
            {
                if (!TryConvert(args[i], ps[i].ParameterType, out values[i]))
                    return Make(s, "error", "argument " + (i + 1) + " '" + args[i] + "' is not a " + ps[i].ParameterType.Name);
            }

            object ret;
            try { ret = method.Invoke(instance, values); }
            catch (TargetInvocationException e)
            {
                var inner = e.InnerException ?? e;
                return Make(s, "fail", "threw " + inner.GetType().Name + ": " + inner.Message);
            }

            string actual = method.ReturnType == typeof(void) ? null : Str(ret);
            if (s.text == null) return Make(s, "pass", s.method + (actual != null ? " returned '" + actual + "'" : " done"));
            if (method.ReturnType == typeof(void)) return Make(s, "error", s.method + " returns nothing to compare with text");
            bool ok = actual != null && (s.match == "contains" ? actual.Contains(s.text) : actual == s.text);
            return Make(s, ok ? "pass" : "fail", "returned '" + actual + "' expected " + (s.match == "contains" ? "contains" : "equals") + " '" + s.text + "'");
        }

        static Type FindType(string fullName)
        {
            foreach (var asm in AppDomain.CurrentDomain.GetAssemblies())
            {
                var t = asm.GetType(fullName, false);
                if (t != null) return t;
            }
            return null;
        }

        static bool TryConvert(string raw, Type t, out object value)
        {
            value = null;
            var inv = CultureInfo.InvariantCulture;
            if (raw == null) return !t.IsValueType;
            if (t == typeof(string)) { value = raw; return true; }
            if (t == typeof(int) && int.TryParse(raw, NumberStyles.Integer, inv, out var i)) { value = i; return true; }
            if (t == typeof(long) && long.TryParse(raw, NumberStyles.Integer, inv, out var l)) { value = l; return true; }
            if (t == typeof(float) && float.TryParse(raw, NumberStyles.Float, inv, out var f)) { value = f; return true; }
            if (t == typeof(double) && double.TryParse(raw, NumberStyles.Float, inv, out var d)) { value = d; return true; }
            if (t == typeof(bool) && bool.TryParse(raw, out var b)) { value = b; return true; }
            if (t.IsEnum && raw.Length > 0 && !char.IsDigit(raw[0]) && raw[0] != '-')
            {
                try { value = Enum.Parse(t, raw, true); return true; } catch (ArgumentException) { return false; }
            }
            return false;
        }

        /// Invariant culture: "1.5", not "1,5" on a Korean/German machine, so replays match everywhere.
        static string Str(object v)
        {
            if (v == null) return "null";
            if (v is bool b) return b ? "true" : "false";
            return System.Convert.ToString(v, CultureInfo.InvariantCulture);
        }

        static Result Checkpoint(Step s)
        {
            if (string.IsNullOrEmpty(s.path)) return Make(s, "error", "checkpoint needs path");
            // Written at the end of the frame; the caller checks the file afterwards.
            ScreenCapture.CaptureScreenshot(s.path);
            return Make(s, "pass", s.path);
        }

        // ---- helpers ----

        static Result Make(Step s, string status, string detail)
        {
            return new Result
            {
                run = s != null ? s.run : null,
                id = s != null ? s.id : 0,
                status = status,
                detail = detail,
                scene = SceneManager.GetActiveScene().name,
                frame = Time.frameCount,
                playing = Application.isPlaying,
                project = System.IO.Path.GetDirectoryName(Application.dataPath),
            };
        }

        static GameObject Find(string path, out string error)
        {
            error = null;
            if (string.IsNullOrEmpty(path)) { error = "no target"; return null; }
            // shortcut: GameObject.Find returns the first of duplicate paths; detect ambiguity when a real project hits it.
            var go = GameObject.Find(path);
            if (go == null) error = "not_found: " + path;
            return go;
        }

        static string PathOf(Transform t)
        {
            var parts = new List<string>();
            for (; t != null; t = t.parent) parts.Add(t.name);
            parts.Reverse();
            return string.Join("/", parts);
        }

        static bool ScreenRect(RectTransform rt, out Rect rect)
        {
            rect = default;
            var canvas = rt.GetComponentInParent<Canvas>();
            if (canvas == null) return false;
            var cam = canvas.renderMode == RenderMode.ScreenSpaceOverlay ? null : canvas.worldCamera;
            var corners = new Vector3[4];
            rt.GetWorldCorners(corners);
            Vector2 min = RectTransformUtility.WorldToScreenPoint(cam, corners[0]);
            Vector2 max = RectTransformUtility.WorldToScreenPoint(cam, corners[2]);
            rect = Rect.MinMaxRect(min.x, min.y, max.x, max.y);
            return true;
        }

        /// Text on this object only (uGUI Text or TextMeshPro, found by reflection so TMP stays optional).
        static string OwnText(GameObject go)
        {
            var ui = go.GetComponent<Text>();
            if (ui != null) return ui.text;
            var tmpType = TmpType();
            if (tmpType == null) return null;
            var tmp = go.GetComponent(tmpType);
            return tmp != null ? (string)tmpType.GetProperty("text").GetValue(tmp) : null;
        }

        /// Own text, else the first text among active children (a button's label).
        static string TextOf(GameObject go)
        {
            var own = OwnText(go);
            if (own != null) return own;
            foreach (Transform child in go.GetComponentsInChildren<Transform>(false))
            {
                if (child == go.transform) continue;
                var t = OwnText(child.gameObject);
                if (t != null) return t;
            }
            return null;
        }

        static Type TmpType()
        {
            if (!_tmpLooked)
            {
                _tmpLooked = true;
                _tmpText = Type.GetType("TMPro.TMP_Text, Unity.TextMeshPro");
            }
            return _tmpText;
        }

        static void Remember(string key, string output)
        {
            Cache[key] = output;
            CacheOrder.Enqueue(key);
            while (CacheOrder.Count > CacheSize) Cache.Remove(CacheOrder.Dequeue());
        }
    }
}
