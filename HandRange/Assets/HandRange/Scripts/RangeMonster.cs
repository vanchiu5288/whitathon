using UnityEngine;

namespace HandRange
{
    public class RangeMonster : MonoBehaviour
    {
        [Min(1)] public int maxHP = 2;
        [Min(0)] public float respawnSeconds = 1.8f;
        public int HP { get; private set; }
        public float LastHit { get; private set; } = -10;
        public bool Alive => HP > 0;

        void OnEnable() => HP = maxHP;

        public bool TakeHit()
        {
            if (!Alive) return false;
            LastHit = Time.time;
            if (--HP > 0) return false;
            Invoke(nameof(Respawn), respawnSeconds);
            foreach (Renderer part in GetComponentsInChildren<Renderer>()) part.enabled = false;
            foreach (Collider shape in GetComponentsInChildren<Collider>()) shape.enabled = false;
            return true;
        }

        void Respawn()
        {
            HP = maxHP;
            foreach (Renderer part in GetComponentsInChildren<Renderer>()) part.enabled = true;
            foreach (Collider shape in GetComponentsInChildren<Collider>()) shape.enabled = true;
        }
    }
}
