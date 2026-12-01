using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.Reflection;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
#if AGENT_QA_INPUTSYSTEM && ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.Controls;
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
        public string text;       // expected text (expect / wait_until / call return value)
        public string match;      // "equals" (default) | "contains"
        public bool absent;       // expect the target NOT to be active in the scene
        public string state;      // expect: "interactable" | "not_interactable"
        public float timeout_s;   // wait_until only; the caller does the waiting
        public string path;       // checkpoint: screenshot file path
        public string name;       // checkpoint label
        public string key;        // press: Input System key name, e.g. "space", "<Keyboard>/enter"
        public float hold_s;      // press: extra hold time; the key is always held at least 2 frames
        public string type;       // call: full type name of a static method's class
        public string component;  // call: component type name on `target` for an instance method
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
        public string value;      // call: the return value as invariant text (null for void)
        public string scene;
        public int frame;
        public bool playing;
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
        public const float MaxHoldSeconds = 10f;
        const int CacheSize = 64;

        static readonly Dictionary<string, string> Cache = new Dictionary<string, string>();
        static readonly Queue<string> CacheOrder = new Queue<string>();
        static readonly Dictionary<string, Type> TmpTypes = new Dictionary<string, Type>();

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

        /// Queues a key press on the Input System. "pass" means the key went in, not that the
        /// game reacted — follow it with expect / wait_until.
        static Result Press(Step s)
        {
#if AGENT_QA_INPUTSYSTEM && ENABLE_INPUT_SYSTEM
            if (string.IsNullOrEmpty(s.key)) return Make(s, "error", "press needs key");
            if (s.hold_s < 0 || s.hold_s > MaxHoldSeconds) return Make(s, "error", "hold_s must be 0.." + MaxHoldSeconds);
            // The real keyboard first: PlayerInput is usually paired with it already. A virtual
            // keyboard only when there is none (batchmode CI).
            var kb = Keyboard.current ?? AgentKeyboard();
            string name = s.key.StartsWith("<Keyboard>/", StringComparison.Ordinal) ? s.key.Substring("<Keyboard>/".Length) : s.key;
            var control = InputControlPath.TryFindChild(kb, name) as KeyControl;
            if (control == null) return Make(s, "error", "unknown key '" + s.key + "' (Input System names: space, enter, a, leftArrow, escape…)");
#if UNITY_EDITOR
            // Spike 2026-11-27: with the Scene view focused, queued keys never reach the game.
            // Batchmode has no editor windows to focus.
            if (!Application.isBatchMode && !FocusGameView(out var focusedName))
                return Make(s, "error", "Game view does not have focus (" + focusedName + ") — keys would be dropped");
#endif
            KeyPresser.Press(kb, control.keyCode, s.hold_s);
            return Make(s, "pass", "pressed " + control.path + PlayerInputNote(kb));
#else
            return Make(s, "error", "press needs the Input System package (com.unity.inputsystem) and Active Input Handling = Input System or Both");
#endif
        }

        /// Invokes a game method the game marked [AgentQa.Callable] — nothing else is reachable.
        /// With `text`, the return value is checked like expect.
        static Result Call(Step s)
        {
            if (string.IsNullOrEmpty(s.method)) return Make(s, "error", "call needs method");
            bool isStatic = !string.IsNullOrEmpty(s.type);
            if (isStatic == !string.IsNullOrEmpty(s.target))
                return Make(s, "error", "call needs either type (static method) or target + component (instance method)");
            if (s.match != null && s.match != "equals" && s.match != "contains")
                return Make(s, "error", "match must be equals or contains, got '" + s.match + "'");

            object instance = null;
            Type t;
            if (isStatic)
            {
                t = FindType(s.type);
                if (t == null) return Make(s, "error", "type not_found: " + s.type);
            }
            else
            {
                if (string.IsNullOrEmpty(s.component)) return Make(s, "error", "call on a target needs component");
                var go = Find(s.target, out var findError);
                if (go == null) return Make(s, "fail", findError);
                var comp = go.GetComponent(s.component);
                if (comp == null) return Make(s, "fail", "no component " + s.component + " on " + s.target);
                instance = comp;
                t = comp.GetType();
            }

            var args = s.args ?? new string[0];
            MethodInfo method = null;
            bool unmarked = false;
            const BindingFlags flags = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance | BindingFlags.Static | BindingFlags.FlattenHierarchy;
            foreach (var mi in t.GetMethods(flags))
            {
                if (mi.Name != s.method || mi.IsStatic != isStatic || mi.GetParameters().Length != args.Length) continue;
                if (!mi.IsDefined(typeof(CallableAttribute), true)) { unmarked = true; continue; }
                if (method != null) return Make(s, "error", "ambiguous: several [Callable] " + t.Name + "." + s.method + " take " + args.Length + " argument(s)");
                method = mi;
            }
            if (method == null)
                return Make(s, "error", unmarked
                    ? t.Name + "." + s.method + " is not marked [AgentQa.Callable] — only marked methods can be called"
                    : "no " + (isStatic ? "static " : "instance ") + "method " + t.Name + "." + s.method + " with " + args.Length + " argument(s)");
            if (typeof(IEnumerator).IsAssignableFrom(method.ReturnType))
                return Make(s, "error", s.method + " returns IEnumerator and would not run — mark a plain method that starts the coroutine");

            var ps = method.GetParameters();
            var values = new object[args.Length];
            for (int i = 0; i < args.Length; i++)
            {
                try { values[i] = ConvertArg(args[i], ps[i].ParameterType); }
                catch (Exception e) { return Make(s, "error", "arg " + (i + 1) + " '" + args[i] + "' is not a " + ps[i].ParameterType.Name + ": " + e.Message); }
            }

            object ret;
            try { ret = method.Invoke(instance, values); }
            catch (TargetInvocationException e)
            {
                // The game threw: that is a finding about the game, not about the test.
                var inner = e.InnerException ?? e;
                return Make(s, "fail", t.Name + "." + s.method + " threw " + inner.GetType().Name + ": " + inner.Message);
            }

            var r = Make(s, "pass", null);
            r.value = ret == null ? null : Convert.ToString(ret, CultureInfo.InvariantCulture);
            if (s.text == null)
            {
                r.detail = method.ReturnType == typeof(void) ? "called " + t.Name + "." + s.method : "returned '" + r.value + "'";
                return r;
            }
            if (method.ReturnType == typeof(void)) return Make(s, "error", s.method + " returns void — nothing to compare with text");
            bool ok = r.value != null && (s.match == "contains" ? r.value.Contains(s.text) : r.value == s.text);
            r.status = ok ? "pass" : "fail";
            r.detail = "returned '" + r.value + "' expected " + (s.match == "contains" ? "contains" : "equals") + " '" + s.text + "'";
            return r;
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
            canvas = canvas.rootCanvas;
            // A Screen Space - Camera / World Space canvas without an assigned camera is drawn
            // by the main camera (common after moving to URP camera stacking).
            var cam = canvas.renderMode == RenderMode.ScreenSpaceOverlay ? null
                : canvas.worldCamera != null ? canvas.worldCamera : Camera.main;
            var corners = new Vector3[4];
            rt.GetWorldCorners(corners);
            Vector2 min = RectTransformUtility.WorldToScreenPoint(cam, corners[0]);
            Vector2 max = RectTransformUtility.WorldToScreenPoint(cam, corners[2]);
            rect = Rect.MinMaxRect(min.x, min.y, max.x, max.y);
            return true;
        }

        /// Text on this object only (uGUI Text or TextMeshPro, found by reflection so TMP stays optional).
        /// A disabled text component is not on screen: an input field hides its placeholder that way.
        static string OwnText(GameObject go)
        {
            var ui = go.GetComponent<Text>();
            if (ui != null && ui.enabled) return ui.text;
            var tmpType = TmpType("TMPro.TMP_Text");
            if (tmpType == null) return null;
            var tmp = go.GetComponent(tmpType) as Behaviour;
            return tmp != null && tmp.enabled ? (string)tmpType.GetProperty("text").GetValue(tmp) : null;
        }

        /// Own text, else an input field's value, else the first text among active children (a button's label).
        static string TextOf(GameObject go)
        {
            var own = OwnText(go);
            if (own != null) return own;
            var input = go.GetComponent<InputField>();
            if (input != null) return input.text;
            var tmpInputType = TmpType("TMPro.TMP_InputField");
            var tmpInput = tmpInputType != null ? go.GetComponent(tmpInputType) : null;
            if (tmpInput != null) return (string)tmpInputType.GetProperty("text").GetValue(tmpInput);
            foreach (Transform child in go.GetComponentsInChildren<Transform>(false))
            {
                if (child == go.transform) continue;
                var t = OwnText(child.gameObject);
                if (t != null) return t;
            }
            return null;
        }

        /// TMP types by name, cached. The assembly is not named here: TMP moved from its own
        /// package into com.unity.ugui in Unity 6, so search whatever is loaded.
        static Type TmpType(string fullName)
        {
            if (!TmpTypes.TryGetValue(fullName, out var t))
            {
                t = FindType(fullName);
                TmpTypes[fullName] = t;
            }
            return t;
        }

        /// Exact full name first; a bare class name only when it is unique.
        static Type FindType(string name)
        {
            Type byShortName = null;
            int shortMatches = 0;
            foreach (var asm in AppDomain.CurrentDomain.GetAssemblies())
            {
                var exact = asm.GetType(name, false);
                if (exact != null) return exact;
                if (name.Contains(".")) continue;
                Type[] types;
                try { types = asm.GetTypes(); }
                catch (ReflectionTypeLoadException e) { types = e.Types; }
                foreach (var t in types)
                    if (t != null && t.Name == name) { byShortName = t; shortMatches++; }
            }
            return shortMatches == 1 ? byShortName : null;
        }

        static object ConvertArg(string raw, Type type)
        {
            if (type == typeof(string)) return raw;
            if (type.IsEnum) return Enum.Parse(type, raw, true);
            return Convert.ChangeType(raw, type, CultureInfo.InvariantCulture);
        }

#if UNITY_EDITOR
        static bool FocusGameView(out string focusedName)
        {
            var gameView = Type.GetType("UnityEditor.GameView, UnityEditor");
            if (gameView != null) UnityEditor.EditorWindow.FocusWindowIfItsOpen(gameView);
            var focused = UnityEditor.EditorWindow.focusedWindow;
            focusedName = focused != null ? focused.GetType().Name : "none";
            return focused != null && focused.GetType() == gameView;
        }
#endif

#if AGENT_QA_INPUTSYSTEM && ENABLE_INPUT_SYSTEM
        static Keyboard AgentKeyboard()
        {
            // GetDevice<T>(string) matches usages, not names — walk the list (spike, trap 2).
            foreach (var d in InputSystem.devices)
                if (d is Keyboard k && d.name == "AgentQA") return k;
            return InputSystem.AddDevice<Keyboard>("AgentQA");
        }

        /// A PlayerInput paired with other devices may ignore this keyboard; say so in the answer.
        static string PlayerInputNote(InputDevice kb)
        {
            foreach (var p in PlayerInput.all)
            {
                bool paired = false;
                foreach (var d in p.devices) if (d == kb) paired = true;
                if (!paired)
                    return "; note: PlayerInput '" + p.name + "' (scheme " + p.currentControlScheme + ") is not paired with " + kb.name + " and may ignore it";
            }
            return "";
        }
#endif

        static void Remember(string key, string output)
        {
            Cache[key] = output;
            CacheOrder.Enqueue(key);
            while (CacheOrder.Count > CacheSize) Cache.Remove(CacheOrder.Dequeue());
        }
    }

#if AGENT_QA_INPUTSYSTEM && ENABLE_INPUT_SYSTEM
    /// Holds one key down and releases it on a later frame. Down and up in the same input
    /// update would be invisible to code that polls isPressed in Update.
    sealed class KeyPresser : MonoBehaviour
    {
        const int MinHoldFrames = 2;
        static KeyPresser _instance;
        Keyboard _keyboard;
        int _releaseFrame;
        float _releaseTime;
        bool _held;

        public static void Press(Keyboard keyboard, Key key, float holdSeconds)
        {
            if (_instance == null)
            {
                var go = new GameObject("AgentQaKeyPresser") { hideFlags = HideFlags.HideInHierarchy };
                DontDestroyOnLoad(go);
                _instance = go.AddComponent<KeyPresser>();
            }
            // A new press replaces the held key: the state event carries only this one.
            InputSystem.QueueStateEvent(keyboard, new KeyboardState(key));
            _instance._keyboard = keyboard;
            _instance._held = true;
            _instance._releaseFrame = Time.frameCount + MinHoldFrames;
            _instance._releaseTime = Time.unscaledTime + holdSeconds;
        }

        void Update()
        {
            if (!_held || Time.frameCount < _releaseFrame || Time.unscaledTime < _releaseTime) return;
            _held = false;
            if (_keyboard != null && _keyboard.added) InputSystem.QueueStateEvent(_keyboard, new KeyboardState());
        }
    }
#endif
}
