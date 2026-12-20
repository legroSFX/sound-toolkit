#if UNITY_EDITOR
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;

public static class SoundBankTest
{
    // Events to check: -events a,b,c on the command line, otherwise the default list.
    static string[] EventsToTest()
    {
        var args = System.Environment.GetCommandLineArgs();
        for (int i = 0; i < args.Length - 1; i++)
            if (args[i] == "-events") return args[i + 1].Split(',');
        return new[] { "sword_swing", "footstep", "coin_pickup", "feed" };
    }

    public static void Run()
    {
        var errors = new List<string>();
        var go = new GameObject("SM");
        var sm = go.AddComponent<SoundManager>();
        // Awake does not run in edit mode for AddComponent in batch mode on all versions: invoke explicitly.
        typeof(SoundManager).GetMethod("Awake", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance).Invoke(sm, null);
        foreach (var ev in EventsToTest())
        {
            int n = sm.VariantCount(ev);
            if (n < 3) { errors.Add(ev + ": expected 3 variants, found " + n); continue; }
            int prev = -1, repeats = 0; var seen = new HashSet<string>(); var order = new List<string>();
            for (int i = 0; i < 60; i++)
            {
                var c = sm.PickClip(ev);
                if (c == null || c.length <= 0.05f) { errors.Add(ev + ": clip null/empty"); break; }
                if (c.channels != 2 || c.frequency != 44100) errors.Add(ev + ": unexpected format " + c.channels + "ch " + c.frequency + "Hz");
                int h = c.name.GetHashCode();
                if (h == prev) repeats++;
                prev = h; seen.Add(c.name); order.Add(c.name);
            }
            for (int b = 0; b + n <= order.Count; b += n)      // shuffle bag: each block of n plays every take once
                if (new HashSet<string>(order.GetRange(b, n)).Count != n) { errors.Add(ev + ": shuffle bag broken at " + b); break; }
            if (repeats > 0) errors.Add(ev + ": same clip repeated back-to-back " + repeats + "x");
            if (seen.Count < 3) errors.Add(ev + ": only " + seen.Count + " distinct clips played");
            Debug.Log("SOUNDBANK " + ev + ": " + n + " variants OK, distinct=" + seen.Count);
        }
        Debug.Log(errors.Count == 0 ? "SOUNDBANK TEST PASS" : "SOUNDBANK TEST FAIL: " + string.Join("; ", errors));
        EditorApplication.Exit(errors.Count == 0 ? 0 : 1);
    }
}
#endif
