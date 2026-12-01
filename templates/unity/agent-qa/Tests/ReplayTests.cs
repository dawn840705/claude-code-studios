using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Text.RegularExpressions;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace AgentQa
{
    /// Replays every saved run in <project>/tests/agent-qa/*.json without an LLM.
    /// The Unity test runner's exit code is the verdict (docs/deterministic-gates.md).
    public class ReplayTests
    {
        const float MaxTotalSeconds = 300f;
        const float MaxWaitSeconds = 30f;

        // JsonUtility ignores unknown keys, so a typo ("txt") would silently weaken an expect.
        static readonly HashSet<string> Keys = new HashSet<string>
            {
                "tc", "scene", "steps", "id", "do", "target", "text", "match", "absent", "state", "timeout_s", "name",
                "key", "hold_s", "component", "method", "args",
            };

        static string MacroDir => Path.GetFullPath(Path.Combine(Application.dataPath, "..", "tests", "agent-qa"));

        public static IEnumerable<string> Macros()
        {
            if (!Directory.Exists(MacroDir)) yield break;
            foreach (var f in Directory.GetFiles(MacroDir, "*.json")) yield return Path.GetFileName(f);
        }

        /// Zero macros would mean zero tests and a green run that checked nothing.
        [Test]
        public void HasReplays()
        {
            Assert.IsNotEmpty(new List<string>(Macros()), "no replays in " + MacroDir + " — nothing was checked");
        }

        [UnityTest, Timeout(310000)]
        public IEnumerator Replay([ValueSource(nameof(Macros))] string file)
        {
            string raw = File.ReadAllText(Path.Combine(MacroDir, file));
            foreach (Match m in Regex.Matches(raw, "\"([A-Za-z_]+)\"\\s*:"))
                Assert.IsTrue(Keys.Contains(m.Groups[1].Value), file + ": unknown key '" + m.Groups[1].Value + "'");
            var macro = JsonUtility.FromJson<Macro>(raw);
            Assert.IsNotNull(macro, file + ": not a macro");
            Assert.IsNotNull(macro.steps, file + ": no steps");
            Assert.IsTrue(System.Array.Exists(macro.steps, s => s.@do == "expect" || s.@do == "wait_until" || s.@do == "call" && s.text != null),
                file + ": no expect/wait_until/call with text — a replay without an oracle proves nothing");

            // Reload the scene every time: one play session runs all macros, and a
            // button clicked by the previous macro must not leak into this one.
            // The scene must be in Build Settings for LoadScene by name.
            Assert.IsFalse(string.IsNullOrEmpty(macro.scene), file + ": 'scene' is required");
            // LoadScene finishes on a later frame, and uGUI raycasts only hit graphics that
            // have been rendered once — wait for both before the first click. Wait on the
            // event, not the name: reloading the same scene keeps the name all along.
            bool loaded = false;
            UnityEngine.Events.UnityAction<Scene, LoadSceneMode> onLoaded = (s, m) => loaded = true;
            SceneManager.sceneLoaded += onLoaded;
            SceneManager.LoadScene(macro.scene);
            float loadStart = Time.realtimeSinceStartup;
            while (!loaded && Time.realtimeSinceStartup - loadStart < MaxWaitSeconds)
                yield return null;
            SceneManager.sceneLoaded -= onLoaded;
            Assert.IsTrue(loaded, file + ": scene '" + macro.scene + "' did not load");
            yield return new WaitForEndOfFrame();
            yield return null;

            float started = Time.realtimeSinceStartup;
            foreach (var step in macro.steps)
            {
                if (step.@do == "checkpoint")
                {
                    step.path = Path.Combine(Application.temporaryCachePath, macro.tc + "-" + step.name + ".png");
                }

                var r = Bridge.Execute(step);
                float waitStart = Time.realtimeSinceStartup;
                float limit = Mathf.Min(step.timeout_s > 0 ? step.timeout_s : 10f, MaxWaitSeconds);
                while (r.status == "pending" && Time.realtimeSinceStartup - waitStart < limit)
                {
                    yield return null;
                    r = Bridge.Execute(step);
                }

                Assert.That(Time.realtimeSinceStartup - started, Is.LessThan(MaxTotalSeconds), file + ": over the 300 s budget");
                Assert.AreEqual("pass", r.status, file + " step " + step.id + " (" + step.@do + " " + step.target + "): " + r.detail);
                yield return null; // let the UI react before the next step, as in an interactive run
            }
        }
    }
}
