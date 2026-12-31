Shader "HandRange/Pop"
{
    Properties { _Color ("Color", Color) = (1,1,1,1) }
    SubShader
    {
        Pass
        {
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"
            float4 _Color;
            struct Output { float4 position:SV_POSITION; float3 normal:TEXCOORD0; };
            Output vert(appdata_base v)
            {
                Output o;
                o.position = UnityObjectToClipPos(v.vertex);
                o.normal = UnityObjectToWorldNormal(v.normal);
                return o;
            }
            fixed4 frag(Output i) : SV_Target
            {
                float3 n = normalize(i.normal);
                float light = saturate(dot(n,normalize(float3(-.5,.84,-.55)))*.6+.52);
                float3 c = _Color.rgb*lerp(float3(.49,.4,.64),float3(1.16,1.18,1.13),light);
                float edge = 1.-abs(n.z);
                c += float3(.13,.22,.30)*edge*edge;
                c += .22 * pow(saturate(dot(n,normalize(float3(-.37,.64,-1.)))),32);
                return fixed4(c,1);
            }
            ENDCG
        }
    }
}
