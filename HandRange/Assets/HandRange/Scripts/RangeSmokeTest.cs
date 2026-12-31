using System;
using UnityEngine;

namespace HandRange
{
    // 僅供自動測試。只擷取遊戲畫面，限時結束。
    public sealed class RangeSmokeTest : MonoBehaviour
    {
        [RuntimeInitializeOnLoadMethod]
        static void Init()
        {
            if (Array.IndexOf(Environment.GetCommandLineArgs(), "-rangeTest") >= 0)
                new GameObject("Smoke Test").AddComponent<RangeSmokeTest>();
        }

        bool captured;
        void Update()
        {
            if (!captured && Time.timeSinceLevelLoad > 1.5f)
            {
                captured = true;
                // Render to a texture for batch-mode players without a visible swap chain.
                var cam = Camera.main;
                var old = RenderTexture.active;
                var rt = RenderTexture.GetTemporary(Screen.width, Screen.height, 24);
                cam.targetTexture = rt;
                cam.Render();
                RenderTexture.active = rt;
                var texture = new Texture2D(rt.width, rt.height, TextureFormat.RGB24, false);
                texture.ReadPixels(new Rect(0,0,rt.width,rt.height),0,0);
                texture.Apply();
                System.IO.File.WriteAllBytes(System.IO.Path.Combine(Application.dataPath, "Stage.png"), texture.EncodeToPNG());
                Destroy(texture);
                cam.targetTexture = null;
                RenderTexture.active = old;
                RenderTexture.ReleaseTemporary(rt);
                ScreenCapture.CaptureScreenshot("HandRange-test.png", 2);
            }
            if (Time.timeSinceLevelLoad > 14f) Application.Quit();
        }
    }
}
