Shader "HandRange/Orbit"
{
    SubShader
    {
        Tags { "Queue"="Background" }
        Pass
        {
            ZWrite Off
            Cull Off
            CGPROGRAM
            #pragma vertex vert_img
            #pragma fragment frag
            #include "UnityCG.cginc"

            float hash(float2 p) {
                p = frac(p * float2(123.34, 345.45));
                p += dot(p, p + 34.345);
                return frac(p.x * p.y);
            }
            float ridge(float x, float seed) {
                float a = floor(x);
                return lerp(hash(float2(a,seed)), hash(float2(a+1,seed)), frac(x));
            }
            fixed4 frag(v2f_img i) : SV_Target
            {
                float2 uv = i.uv;
                float aspect = _ScreenParams.x / _ScreenParams.y;
                float2 pos = uv * float2(aspect, 1);
                float3 sky = lerp(float3(.29,.20,.53), float3(.028,.045,.145), smoothstep(.2,.93,uv.y));
                sky += float3(.37,.095,.14) * exp(-abs(uv.y-.27)*10);
                sky += float3(.015,.095,.17) * saturate(1.-length(pos-float2(.13,.6))*1.7);
                float2 stars = pos*28;
                float n = hash(floor(stars));
                float2 spot = frac(stars)-.2-float2(n,frac(n*67.))*.6;
                float shine = .6 + .3*sin(n*62.+_Time.y*2.);
                sky += step(.72,n) * shine * (1.-smoothstep(.01,.054,length(spot))) * float3(.7,.89,1.);

                // Planet and its two elliptical rings.
                float2 planet = pos - float2(.805*aspect,.755);
                float2 orbit = mul(float2x2(.935,-.355,.355,.935),planet);
                float r = length(planet);
                float ellipse = length(orbit*float2(1.,5.6));
                float rings = 1.-smoothstep(.003,.006,abs(ellipse-.16));
                rings += (1.-smoothstep(.010,.013,abs(ellipse-.139)))*.6;
                float3 planetColor = lerp(float3(.23,.18,.45),float3(.62,.45,.77),saturate(.52+orbit.y*5-orbit.x*4));
                planetColor += .024*sin(orbit.y*236);
                sky = lerp(sky,planetColor,1.-smoothstep(.086,.087,r));
                sky += float3(.22,.25,.42)*rings*step(.001, max(r-.087,-orbit.y));

                float peak = ridge(pos.x*9.,23.)*.14+ridge(pos.x*24.,17.)*.035;
                if (uv.y < .205+peak) sky = float3(.23,.175,.43);
                if (uv.y < .165+ridge(pos.x*7.,5.)*.115) sky = float3(.135,.118,.31);
                if (uv.y < .155+ridge(pos.x*14.,7.)*.079) sky = float3(.079,.08,.215);
                if (uv.y < .175) {
                    float y = .175-uv.y;
                    float2 grid = float2((pos.x-aspect*.5)*2.5,.6)/(y+.11);
                    float2 gridDist = abs(frac(grid+.5)-.5);
                    sky = lerp(float3(.045,.052,.15),float3(.145,.13,.33),1.-y*5.);
                    sky += float3(.037,.055,.09)*(1.-smoothstep(.001,.018,min(gridDist.x,gridDist.y)));
                    sky += float3(.095,.08,.17)*exp(-y*110.);
                }
                return fixed4(sky,1);
            }
            ENDCG
        }
    }
}
