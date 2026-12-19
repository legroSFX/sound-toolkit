using System.Collections;
using System.Collections.Generic;
using System.IO;
using UnityEngine;

// Pixel-art demo: a skeleton mage walks up to a slime, casts 3 fireballs, picks up the coin.
// Every sound goes through SoundManager.Play("<event>"), the same call a real game would use.
// Headless capture mode: writes frames + events.json (what played, when) for building a video.
public class DemoRunner : MonoBehaviour
{
    const int FPS = 30, RTW = 1280, RTH = 720;
    class Anim { public Sprite[] f; }
    Dictionary<string, Sprite[]> sp = new Dictionary<string, Sprite[]>();
    SpriteRenderer mage, slime, coin;
    Camera cam; RenderTexture rt; Texture2D shot;
    float clock; int frame; string outDir;
    string mageState = "idle"; string slimeState = "idle"; float slimeFlash;
    float coinT = -1; Vector2 coinBase;
    List<Fx> fx = new List<Fx>();
    readonly List<Ev> log = new List<Ev>();
    [System.Serializable] public class Ev { public float t; public string ev, clip; public float pitch, db; }
    [System.Serializable] class Log { public List<Ev> events; public float duration; public int fps; }
    class Fx { public SpriteRenderer r; public string kind; public float t0; public float vx; }

    Sprite[] Load(string file, int w, int h, float px = 0.5f, float py = 0f)
    {
        var tex = new Texture2D(2, 2, TextureFormat.RGBA32, false) { filterMode = FilterMode.Point, wrapMode = TextureWrapMode.Clamp };
        tex.LoadImage(File.ReadAllBytes(Path.Combine(Application.dataPath, "DemoArt", file)));
        tex.filterMode = FilterMode.Point;
        int n = tex.width / w; var r = new Sprite[n];
        for (int i = 0; i < n; i++) r[i] = Sprite.Create(tex, new Rect(i * w, 0, w, h), new Vector2(px, py), 1f);
        return r;
    }

    SpriteRenderer Spawn(string name, Sprite s, Vector2 pos, int order)
    {
        var go = new GameObject(name); var r = go.AddComponent<SpriteRenderer>();
        r.sprite = s; r.sortingOrder = order; go.transform.position = pos; return r;
    }

    void Awake()
    {
        Time.captureFramerate = FPS;
        var args = System.Environment.GetCommandLineArgs();
        outDir = "demo_out";
        for (int i = 0; i < args.Length - 1; i++) if (args[i] == "-demoOut") outDir = args[i + 1];
        Directory.CreateDirectory(Path.Combine(outDir, "frames"));
        sp["mage"] = Load("mage.png", 24, 28); sp["fireball"] = Load("fireball.png", 16, 16, 0.5f, 0.5f);
        sp["explosion"] = Load("explosion.png", 32, 32, 0.5f, 0.5f); sp["slime"] = Load("slime.png", 24, 16);
        sp["coin"] = Load("coin.png", 8, 8); sp["bg"] = Load("bg.png", 320, 180, 0.5f, 0.5f);
        Spawn("bg", sp["bg"][0], Vector2.zero, -10);
        mage = Spawn("mage", sp["mage"][0], new Vector2(-95, -60), 5);
        slime = Spawn("slime", sp["slime"][0], new Vector2(65, -60), 4);
        var camGo = new GameObject("cam"); cam = camGo.AddComponent<Camera>();
        cam.orthographic = true; cam.orthographicSize = 60; cam.clearFlags = CameraClearFlags.SolidColor; cam.backgroundColor = Color.black;
        camGo.transform.position = new Vector3(0, -30, -10);
        rt = new RenderTexture(RTW, RTH, 24, RenderTextureFormat.ARGB32) { filterMode = FilterMode.Point };
        cam.targetTexture = rt; shot = new Texture2D(RTW, RTH, TextureFormat.RGB24, false);
        SoundManager.Played += (ev, clip, pitch, db) => log.Add(new Ev { t = clock, ev = ev, clip = clip, pitch = pitch, db = db });
        gameObject.AddComponent<SoundManager>();
    }

    void Start() { StartCoroutine(Script()); }

    // ---------------------------------------------------------------- story
    IEnumerator Walk(float toX, float dur, float stepEvery = 0.3f)
    {
        mageState = "walk"; float x0 = mage.transform.position.x, t = 0, nextStep = 0;
        while (t < dur)
        {
            t += Time.deltaTime;
            mage.transform.position = new Vector3(Mathf.Lerp(x0, toX, t / dur), -60, 0);
            if (t >= nextStep) { SoundManager.Play("footstep"); nextStep += stepEvery; }
            yield return null;
        }
        mageState = "idle";
    }

    IEnumerator Script()
    {
        yield return Wait(0.8f);
        yield return Walk(-35, 2.0f);
        yield return Wait(0.3f);
        int hp = 3;
        for (int i = 0; i < 3; i++)
        {
            mageState = "cast0"; SoundManager.Play("fireball_cast"); yield return Wait(0.3f);
            mageState = "cast1";
            var fb = Spawn("fireball", sp["fireball"][0], new Vector2(mage.transform.position.x + 26, -42), 8);
            fx.Add(new Fx { r = fb, kind = "fireball", t0 = clock, vx = 130 });
            SoundManager.Play("fireball_release");
            yield return Wait(0.25f); mageState = "idle";
            while (fb != null && fb.transform.position.x < slime.transform.position.x - 8) yield return null;
            Destroy(fb.gameObject); fx.RemoveAll(f => f.r == null);
            fx.Add(new Fx { r = Spawn("boom", sp["explosion"][0], new Vector2(slime.transform.position.x - 4, -46), 9), kind = "explosion", t0 = clock });
            SoundManager.Play("fireball_hit"); hp--;
            if (hp > 0) { SoundManager.Play("slime_hurt"); slimeFlash = 0.18f; }
            else { SoundManager.Play("slime_die"); slimeState = "dead"; }
            yield return Wait(i < 2 ? 1.0f : 0.8f);
        }
        coinBase = new Vector2(slime.transform.position.x - 10, -58); coinT = 0; coin = Spawn("coin", sp["coin"][0], coinBase + Vector2.up * 30, 6);
        yield return Wait(0.9f);
        yield return Walk(coinBase.x - 10, 2.3f);
        SoundManager.Play("coin_pickup"); Destroy(coin.gameObject); coin = null;
        yield return Wait(1.2f);
        File.WriteAllText(Path.Combine(outDir, "events.json"), JsonUtility.ToJson(new Log { events = log, duration = clock, fps = FPS }, true));
        Debug.Log("DEMO DONE frames=" + frame + " events=" + log.Count);
#if UNITY_EDITOR
        UnityEditor.EditorApplication.Exit(0);
#else
        Application.Quit();
#endif
    }
    IEnumerator Wait(float s) { float t = 0; while (t < s) { t += Time.deltaTime; yield return null; } }

    // ---------------------------------------------------------------- animation
    void Update()
    {
        clock += Time.deltaTime;
        var m = sp["mage"]; int k = (int)(clock * 4);
        switch (mageState)
        {
            case "walk": mage.sprite = m[2 + (int)(clock * 6) % 2]; break;
            case "cast0": mage.sprite = m[4]; break;
            case "cast1": mage.sprite = m[5]; break;
            default: mage.sprite = m[k % 2]; break;
        }
        var s = sp["slime"];
        if (slimeState == "dead") slime.sprite = s[3];
        else slime.sprite = slimeFlash > 0 ? s[2] : s[(int)(clock * 2.5f) % 2];
        slimeFlash -= Time.deltaTime;
        foreach (var f in fx.ToArray())
        {
            if (f.r == null) continue;
            if (f.kind == "fireball")
            {
                f.r.transform.position += new Vector3(f.vx * Time.deltaTime, 0, 0);
                f.r.sprite = sp["fireball"][(int)((clock - f.t0) * 16) % 4];
            }
            else
            {
                int i = (int)((clock - f.t0) * 16);
                if (i >= 6) { Destroy(f.r.gameObject); fx.Remove(f); } else f.r.sprite = sp["explosion"][i];
            }
        }
        if (coin != null)
        {
            coinT += Time.deltaTime;
            float y = coinBase.y + Mathf.Abs(Mathf.Sin(coinT * 5f)) * Mathf.Max(0f, 28f - coinT * 14f);
            coin.transform.position = new Vector3(coinBase.x, y, 0);
            coin.sprite = sp["coin"][(int)(coinT * 10) % 4];
        }
    }

    // WaitForEndOfFrame does not fire in batchmode, so render and read back explicitly after all updates.
    void LateUpdate()
    {
        cam.Render();
        RenderTexture.active = rt;
        shot.ReadPixels(new Rect(0, 0, RTW, RTH), 0, 0); shot.Apply();
        RenderTexture.active = null;
        File.WriteAllBytes(Path.Combine(outDir, "frames", "f_" + frame.ToString("D5") + ".png"), shot.EncodeToPNG());
        frame++;
    }
}
