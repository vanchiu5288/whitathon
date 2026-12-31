using System.Collections.Generic;
using UnityEngine;

namespace HandRange
{
    // 僅示範場景使用。接到既有遊戲時只需接收器或射擊元件。
    [RequireComponent(typeof(HandGunShooter))]
    public sealed class RangeGame : MonoBehaviour
    {
        public Shader skyShader, bodyShader;
        readonly Vector2[] centers = { new Vector2(.50f,.58f), new Vector2(.24f,.40f), new Vector2(.76f,.40f) };
        readonly Color[] colors = { Hex(0xff9475), Hex(0x65e6c5), Hex(0xffcf54) };
        readonly RangeMonster[] monsters = new RangeMonster[3];
        readonly Transform[] bodies = new Transform[3];
        readonly Dictionary<Color, Material> materials = new Dictionary<Color, Material>();
        readonly Color ink = Hex(0x161539), white = Hex(0xfffdf2), mint = Hex(0x74ffe1);
        Camera view;
        HandGunReceiver receiver;
        HandGunShooter shooter;
        GameObject stage;
        Transform sky;
        Material skyMaterial;
        int shots, hits, kills;
        float firedAt = -5;
        bool didHit, didKill;
        Vector2 impact;
        GUIStyle label;

        static Color Hex(int rgb) => new Color32((byte)(rgb >> 16), (byte)(rgb >> 8), (byte)rgb, 255);

        void Start()
        {
            Application.runInBackground = true;
            QualitySettings.vSyncCount = 0;
            Application.targetFrameRate = 60;
            view = GetComponent<Camera>();
            receiver = GetComponent<HandGunReceiver>();
            shooter = GetComponent<HandGunShooter>();
            shooter.ShotResolved += OnShot;
            stage = new GameObject("Orbit");
            skyMaterial = new Material(skyShader);
            sky = Shape(stage.transform, PrimitiveType.Quad, "Sky", skyMaterial, 0, 0, 8, 1, 1, 1);
            for (int i = 0; i < monsters.Length; ++i) CreateMonster(i);
            MoveTargets();
            Debug.Log($"HandRange ready. Listening={receiver.Listening} port={receiver.port}");
        }

        void OnDestroy()
        {
            if (shooter != null) shooter.ShotResolved -= OnShot;
            Destroy(stage);
            Destroy(skyMaterial);
            foreach (var mat in materials.Values) Destroy(mat);
        }

        Material Paint(Color color)
        {
            if (!materials.TryGetValue(color, out var mat))
            {
                mat = new Material(bodyShader) { color = color };
                materials.Add(color, mat);
            }
            return mat;
        }

        static Transform Shape(Transform parent, PrimitiveType type, string title, Material mat,
                               float x, float y, float z, float w, float h, float d, float tilt = 0)
        {
            var obj = GameObject.CreatePrimitive(type);
            obj.name = title;
            var collider = obj.GetComponent<Collider>();
            collider.enabled = false;
            Destroy(collider);
            obj.GetComponent<Renderer>().sharedMaterial = mat;
            var t = obj.transform;
            t.SetParent(parent, false);
            t.localPosition = new Vector3(x,y,z);
            t.localScale = new Vector3(w,h,d);
            t.localRotation = Quaternion.Euler(0,0,tilt);
            return t;
        }

        void CreateMonster(int i)
        {
            var root = new GameObject(new[] {"Pip", "Mochi", "Bean"}[i]);
            root.transform.SetParent(stage.transform, false);
            root.AddComponent<SphereCollider>().radius = 1.03f;
            monsters[i] = root.AddComponent<RangeMonster>();
            Transform body = new GameObject("Body").transform;
            body.SetParent(root.transform, false);
            bodies[i] = body;
            var color = colors[i];
            var shade = Color.Lerp(color, ink, .37f);
            void Oval(string part, Color tint, float x, float y, float z, float w, float h, float d, float tilt = 0)
                => Shape(body, PrimitiveType.Sphere, part, Paint(tint), x,y,z,w,h,d,tilt);

            Oval("Jelly", color, 0,0,0, 2.06f,1.77f,1.56f);
            Oval("Belly", Color.Lerp(white,color,.32f), 0,-.46f,-.54f, 1.22f,.65f,.38f);
            Oval("Mouth", ink, 0,-.16f,-.801f, .25f,.15f,.07f);
            Oval("Tongue", Hex(0xfb6688), 0,-.20f,-.84f, .128f,.066f,.035f);
            for (int sign = -1; sign <= 1; sign += 2)
            {
                float s = sign;
                Oval("Foot", shade, .5f*s,-.75f,0, .56f,.46f,.65f, 22*s);
                Oval("Wing", shade, 1.01f*s,0,.13f, .47f,.89f,.45f, -45*s);
                Oval("Ear", color, .59f*s,.72f,0, .37f,i == 1 ? .98f : .65f,.42f, -28*s);
                Oval("Eye", white, .33f*s,.16f,-.705f, .52f,.59f,.27f);
                Oval("Pupil", ink, .30f*s,.14f,-.84f, .297f,.38f,.095f);
                Oval("Glint", white, .30f*s-.05f,.22f,-.887f, .085f,.10f,.035f);
                Oval("Cheek", Hex(0xff6990), .63f*s,-.13f,-.604f, .245f,.121f,.08f, s*8);
                if (i == 0) Oval("Brow", ink, .35f*s,.415f,-.8f, .45f,.119f,.1f, 21*s);
                if (i == 2) Oval("Horn", white, .58f*s,.91f,-.1f, .24f,.48f,.32f, -29*s);
            }
            if (i == 0)
            {
                Oval("Antenna", shade, 0,.96f,.04f, .09f,.58f,.09f);
                Oval("Beacon", colors[2], 0,1.23f,.04f, .31f,.31f,.31f);
            }
        }

        void MoveTargets()
        {
            float height = view.orthographicSize * 2;
            sky.localScale = new Vector3(height*view.aspect,height,1);
            float size = Mathf.Min(1, view.aspect / 1.42f);
            for (int i=0; i<monsters.Length; ++i)
            {
                float a = Time.time * 1.65f + i*2;
                Transform t = monsters[i].transform;
                t.position = view.ViewportToWorldPoint(new Vector3(centers[i].x,centers[i].y,10))
                           + new Vector3(.13f*Mathf.Sin(.65f*a),.115f*Mathf.Cos(a),0)*size;
                t.localScale = Vector3.one * size;
                float recoil = Mathf.Clamp01(1 - (Time.time - monsters[i].LastHit)*6);
                bodies[i].localScale = new Vector3(1+.14f*recoil,1-.23f*recoil,1);
                bodies[i].localRotation = Quaternion.Euler(0,5*Mathf.Sin(a),4*Mathf.Sin(a)+recoil*10);
            }
        }

        void Update()
        {
            MoveTargets();
            if (Input.GetKeyDown(KeyCode.Escape)) Application.Quit();
            if (!receiver.Connected && Input.GetMouseButtonDown(0))
                shooter.Shoot(view.ScreenToViewportPoint(Input.mousePosition));
        }

        void OnShot(Vector2 point, RangeMonster monster, bool killed)
        {
            shots++;
            didHit = monster != null;
            didKill = killed;
            if (didHit) hits++;
            if (didKill) kills++;
            firedAt = Time.time;
            impact = point;
            Debug.Log($"HandRange shot={shots} target={(didHit?monster.name:"miss")} hits={hits} kills={kills}");
        }

        static void Box(float x,float y,float w,float h,Color color)
        {
            GUI.color = color;
            GUI.DrawTexture(new Rect(x,y,w,h), Texture2D.whiteTexture);
            GUI.color = Color.white;
        }

        void Text(string text, float x,float y,float w,int font,Color color,
                  TextAnchor align = TextAnchor.MiddleLeft)
        {
            label.fontSize = font;
            label.alignment = align;
            label.normal.textColor = color;
            GUI.Label(new Rect(x,y,w,font+10),text,label);
        }

        static void Cross(float x, float y, float gap, float width, float length, Color color)
        {
            Box(x-width/2,y-gap-length,width,length,color);
            Box(x-width/2,y+gap,width,length,color);
            Box(x-gap-length,y-width/2,length,width,color);
            Box(x+gap,y-width/2,length,width,color);
        }

        void OnGUI()
        {
            if (Event.current.type != EventType.Repaint || sky == null) return;
            if (label == null) label = new GUIStyle(GUI.skin.label) { fontStyle = FontStyle.Bold };
            float scale = Mathf.Min(Screen.height / 720f, Screen.width / 1050f);
            float w = Screen.width / scale, h = Screen.height / scale;
            GUI.matrix = Matrix4x4.Scale(new Vector3(scale, scale, 1));
            Color dim = Hex(0xbbc4ef);
            Box(35,31,5,42,mint);
            Text("ORBIT  /  01",50,23,220,14,mint);
            Text("HAND RANGE",49,42,320,26,white);
            Text("SHOTS",w-331,23,92,14,dim,TextAnchor.MiddleCenter);
            Text("HITS",w-228,23,92,14,dim,TextAnchor.MiddleCenter);
            Text("K.O.",w-125,23,92,14,mint,TextAnchor.MiddleCenter);
            Text(shots.ToString("00"),w-331,42,92,27,white,TextAnchor.MiddleCenter);
            Text(hits.ToString("00"),w-228,42,92,27,white,TextAnchor.MiddleCenter);
            Text(kills.ToString("00"),w-125,42,92,27,mint,TextAnchor.MiddleCenter);

            for (int i=0; i<monsters.Length; ++i)
            {
                var m = monsters[i];
                var v = view.WorldToViewportPoint(m.transform.position);
                float x = v.x*w, y = (1-v.y)*h;
                if (!m.Alive) continue;
                float top = y - 1.58f * h / 10 * m.transform.localScale.x;
                Box(x-37,top-3,74,12,ink);
                for (int j=0; j<m.maxHP; ++j)
                    Box(x-34+j*70f/m.maxHP,top,70f/m.maxHP-2,6,j<m.HP?colors[i]:Hex(0x48486c));
            }
            string status = !receiver.Listening ? "PORT BUSY" : !receiver.Connected ? "MOUSE MODE"
                          : receiver.Armed ? "READY" : receiver.Aiming ? "AIM" : "CONNECTED";
            string guide = !receiver.Listening ? "Close the other game window" :
                           !receiver.Connected ? "Start tracking or click a target" :
                           receiver.Armed ? "Lower your thumb to fire" :
                           receiver.Aiming ? "Raise your thumb to arm" : "Point your index finger and curl the other three";
            Color signal = receiver.Armed ? mint : colors[2];
            Box(36,h-47,10,10,signal);
            Text(status,55,h-56,197,17,signal);
            Text(guide,w*.5f-280,h-58,560,19,white,TextAnchor.MiddleCenter);
            Text("ESC   /   EXIT",w-195,h-54,160,14,dim,TextAnchor.MiddleRight);

            float age = Time.time - firedAt;
            if (age < .46f)
            {
                float x = impact.x*w, y = (1-impact.y)*h;
                float t = age/.46f;
                Color tint = didHit ? mint : colors[0];
                tint.a = 1-t*t;
                for (int i=0; i<12; ++i)
                {
                    float a = i*Mathf.PI/6, r = (didKill ? 114 : 62)*Mathf.Sqrt(t);
                    float d = (i%2 == 0 ? 10:6)*(1-t);
                    Box(x+r*Mathf.Cos(a)-d/2,y+r*Mathf.Sin(a)-d/2,d,d,tint);
                }
                Text(didKill ? "K.O.!" : didHit ? "HIT" : "MISS",x-80,y-55-65*t,160,24,tint,TextAnchor.MiddleCenter);
            }
            if (receiver.Aiming)
            {
                float x = receiver.Aim.x*w, y = (1-receiver.Aim.y)*h;
                float gap = 8 + Mathf.Max(0, 1-age*6)*9;
                Cross(x,y,gap-1,6,15,ink);
                Cross(x,y,gap,3,13,signal);
                Box(x-2,y-2,4,4,white);
            }
            GUI.matrix = Matrix4x4.identity;
        }
    }
}
