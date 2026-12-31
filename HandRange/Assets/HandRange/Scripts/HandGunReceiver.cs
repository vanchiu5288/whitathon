using System;
using System.Net;
using System.Net.Sockets;
using System.Text;
using UnityEngine;

namespace HandRange
{
    // 獨立接收元件。事件與座標都在 Unity 主執行緒更新。
    public sealed class HandGunReceiver : MonoBehaviour
    {
        [Range(1, 65535)] public int port = 5052;
        public bool Connected { get; private set; }
        public bool Aiming { get; private set; }
        public bool Armed { get; private set; }
        public bool Listening => udp != null;
        public Vector2 Aim { get; private set; } = new Vector2(.5f, .5f);
        public event Action<Vector2> Fired;

        [Serializable]
        private class Packet
        {
            public int v, session, seq;
            public float x, y;
            public bool aiming, armed, fire;
        }

        UdpClient udp;
        IPEndPoint peer = new IPEndPoint(IPAddress.Loopback, 0);
        int session, sequence;
        float lastSeen;

        void OnEnable()
        {
            try
            {
                udp = new UdpClient(new IPEndPoint(IPAddress.Loopback, port));
                udp.Client.Blocking = false;
            }
            catch (SocketException e)
            {
                OnDisable();
                Debug.LogError($"UDP {port} unavailable. Close any other HandRange player. {e.Message}");
            }
        }

        void Update()
        {
            if (udp == null) return;
            try
            {
                // 限制每幀讀取次數，逐包處理以保留兩次畫面更新間的開火。
                for (int i = 0; i < 64 && udp.Available > 0; ++i)
                {
                    byte[] bytes = udp.Receive(ref peer);
                    if (bytes.Length < 2 || bytes.Length > 512) continue;
                    Packet p;
                    try { p = JsonUtility.FromJson<Packet>(Encoding.UTF8.GetString(bytes)); }
                    catch (ArgumentException) { continue; }
                    if (p == null || p.v != 1 || p.session <= 0 || p.seq <= 0 ||
                        !(p.x >= 0 && p.x <= 1 && p.y >= 0 && p.y <= 1)) continue;
                    if (p.session == session && p.seq <= sequence) continue;
                    session = p.session;
                    sequence = p.seq;
                    lastSeen = Time.unscaledTime;
                    Connected = true;
                    Aiming = p.aiming;
                    Armed = Aiming && p.armed;
                    // OpenCV 左上原點 -> Unity viewport 左下原點。取景時已左右鏡射。
                    if (Aiming) Aim = new Vector2(p.x, 1 - p.y);
                    if (Aiming && p.fire) Fired?.Invoke(Aim);
                }
            }
            catch (SocketException e)
            {
                if (e.SocketErrorCode != SocketError.WouldBlock) Debug.LogWarning(e.Message);
            }
            if (Time.unscaledTime - lastSeen > .4f) Connected = Aiming = Armed = false;
        }

        void OnDisable()
        {
            udp?.Close();
            udp = null;
            Connected = Aiming = Armed = false;
        }
    }
}
