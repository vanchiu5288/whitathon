using System;
using UnityEngine;

namespace HandRange
{
    [RequireComponent(typeof(Camera), typeof(HandGunReceiver))]
    public sealed class HandGunShooter : MonoBehaviour
    {
        public LayerMask hitLayers = ~0;
        public event Action<Vector2, RangeMonster, bool> ShotResolved;
        HandGunReceiver receiver;
        Camera view;

        void OnEnable()
        {
            view = GetComponent<Camera>();
            receiver = GetComponent<HandGunReceiver>();
            receiver.Fired += Shoot;
        }

        void OnDisable() => receiver.Fired -= Shoot;

        public void Shoot(Vector2 viewport)
        {
            Ray ray = view.ViewportPointToRay(viewport);
            RangeMonster target = null;
            if (Physics.Raycast(ray, out RaycastHit hit, view.farClipPlane, hitLayers,
                                QueryTriggerInteraction.Ignore))
                target = hit.collider.GetComponentInParent<RangeMonster>();
            bool killed = target != null && target.TakeHit();
            ShotResolved?.Invoke(viewport, target, killed);
        }
    }
}
