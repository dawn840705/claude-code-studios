using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

namespace AgentQa
{
    /// One step of a test, as the agent sends it and as a saved replay stores it.
    /// The agent acts ONLY through steps, so a successful run is already a replay.
    [Serializable]
    public class Step
    {
        public string run;        // run id; with `id` it makes a retried command idempotent
        public int id;
        public string @do;        // snapshot | click | expect | wait_until | checkpoint
        public string target;     // hierarchy path, e.g. "Canvas/Shop/BuyBtn"
        public string text;       // expected text (expect / wait_until)
        public string match;      // "equals" (default) | "contains"
        public bool absent;       // expect the target NOT to be active in the scene
        public string state;      // expect: "interactable" | "not_interactable"
        public float timeout_s;   // wait_until only; the caller does the waiting
        public string path;       // checkpoint: screenshot file path
        public string name;       // checkpoint label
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
