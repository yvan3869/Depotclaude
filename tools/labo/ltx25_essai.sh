#!/bin/bash
# Essai de LTX-2.5 (image vers video avec son, version distillee en deux passes) sur le disque temporaire du pod : rien ne reste sur le volume.
# Modele et lecteur de texte : fiche officielle de Civitai (cle du proprietaire, transmise au pod). VAE et agrandisseur : copie publique,
# verifiee octet pour octet contre les empreintes du depot officiel de Lightricks.
# Entrees dans $IN : essais.json (liste de {nom, image, prompt, largeur, hauteur, secondes, graine}) et les images de depart.
C=/workspace/runpod-slim/ComfyUI
M=https://huggingface.co/comfyicu/LTX-2.5/resolve/main
LIENS=""
menage() { for l in $LIENS; do [ -L "$l" ] && rm -f "$l"; done; }
trap menage EXIT
T0=$(date +%s)
[ -n "$CIVITAI_TOKEN" ] || { echo "LABO: ARRET, cle Civitai absente du pod"; exit 3; }
mkdir -p $LABO_TMP/diffusion_models $LABO_TMP/text_encoders $LABO_TMP/vae $LABO_TMP/latent_upscale_models
( curl -s -L --retry 5 -H "Authorization: Bearer $CIVITAI_TOKEN" -o $LABO_TMP/diffusion_models/ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors "https://civitai.com/api/download/models/3220250" ) &
( curl -s -L --retry 5 -H "Authorization: Bearer $CIVITAI_TOKEN" -o $LABO_TMP/text_encoders/gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors "https://civitai.com/api/download/models/3220250?type=Text%20Encoder&format=SafeTensor&fp=int8" ) &
( curl -s -L --retry 5 -o $LABO_TMP/vae/ltx-2.5-video-vae-bf16.safetensors $M/vae/ltx-2.5-video-vae-bf16.safetensors ) &
( curl -s -L --retry 5 -o $LABO_TMP/vae/ltx-2.5-audio-vae-bf16.safetensors $M/vae/ltx-2.5-audio-vae-bf16.safetensors ) &
( curl -s -L --retry 5 -o $LABO_TMP/latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors $M/latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors ) &
wait
unset CIVITAI_TOKEN
verif() { s=$(sha256sum $LABO_TMP/$1 | cut -c1-16); [ "$s" = "$2" ] || { echo "LABO: ARRET, empreinte inattendue pour $1 ($s)"; exit 3; }; }
verif vae/ltx-2.5-video-vae-bf16.safetensors 847e14ca7f3355de
verif vae/ltx-2.5-audio-vae-bf16.safetensors c52733d37f6a7fb7
verif latent_upscale_models/ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors eb5a71fe4068ee87
verif diffusion_models/ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors c4279eeff115cbea
verif text_encoders/gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors 6ce688a0aa98a5fa
mkdir -p $C/models/latent_upscale_models
for f in $(cd $LABO_TMP && ls */*.safetensors); do ln -s $LABO_TMP/$f $C/models/$f && LIENS="$LIENS $C/models/$f"; done
echo "LABO: modeles telecharges et verifies en $(( $(date +%s) - T0 )) s ($(du -s -BG $LABO_TMP | cut -f1))"
for i in $(seq 60); do curl -s -m 5 -o /dev/null http://127.0.0.1:8188/system_stats && break; sleep 5; done
cat > $LABO_TMP/essai.py <<'PY'
import json, os, shutil, sys, time, urllib.request, uuid
U, OUT, IN = "http://127.0.0.1:8188", os.environ["OUT"], os.environ["IN"]
def get(p):
    return json.load(urllib.request.urlopen(U + p, timeout=60))
def post(p, d):
    try:
        return json.load(urllib.request.urlopen(urllib.request.Request(U + p, data=json.dumps(d).encode(), headers={"Content-Type": "application/json"}), timeout=120))
    except urllib.error.HTTPError as e:
        print("LABO: refus de ComfyUI :", e.read().decode()[:600].replace("\n", " ")); raise
TYPES = ("LTXVPreprocess", "LTXVConditioning", "EmptyLTXVLatentVideo", "LTXVImgToVideoInplace", "LTXVEmptyLatentAudio", "LTXVConcatAVLatent", "LTXVSeparateAVLatent",
         "LTXVDualCFGGuider", "ManualSigmas", "LTXVLatentUpsampler", "LatentUpscaleModelLoader", "VAEDecodeTiled", "LTXVAudioVAEDecode", "CLIPTextEncode",
         "CreateVideo", "SaveVideo", "UNETLoader", "CLIPLoader", "VAELoader", "SamplerCustomAdvanced", "RandomNoise", "KSamplerSelect", "LoadImage")
info = {t: get(f"/object_info/{t}").get(t) for t in TYPES}
json.dump(info, open(f"{OUT}/object_info.json", "w"), indent=1)
manque = [t for t, v in info.items() if not v]
if manque:
    print("LABO: ARRET, noeuds absents de ce ComfyUI :", manque); sys.exit(4)
def noeud(t, liens, valeurs):
    """Remplit les entrees d'un noeud : les liens par leur nom, puis les valeurs dans l'ordre des entrees restantes (celui de l'interface)."""
    spec, inp, v = info[t]["input"], dict(liens), list(valeurs)
    for nom, s in list((spec.get("required") or {}).items()) + list((spec.get("optional") or {}).items()):
        if nom in inp:
            continue
        ty = s[0]
        if isinstance(ty, list) or ty in ("INT", "FLOAT", "STRING", "BOOLEAN", "COMBO"):
            if v:
                inp[nom] = v.pop(0)
    return {"class_type": t, "inputs": inp}
SORTIES = [{"format": "auto", "format.codec": "auto"}, {"format": "mp4", "format.codec": "h264", "format.codec.encoding": "auto"}, {"format": "mp4", "format.codec": "auto"}, {"format": "auto"}]
NEG = "pc game, console game, video game, cartoon, childish, ugly"
def graphe(e, image, sortie=0):
    w, h, n = int(e.get("largeur", 704)), int(e.get("hauteur", 1280)), int(float(e.get("secondes", 5)) * 24) + 1
    g = {"unet": noeud("UNETLoader", {}, ["ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors", "default"]),
         "clip": noeud("CLIPLoader", {}, ["gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors", "ltxv", "default"]),
         "vae": noeud("VAELoader", {}, ["ltx-2.5-video-vae-bf16.safetensors"]),
         "avae": noeud("VAELoader", {}, ["ltx-2.5-audio-vae-bf16.safetensors"]),
         "agr": noeud("LatentUpscaleModelLoader", {}, ["ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors"]),
         "img": noeud("LoadImage", {}, [image]),
         "pre": noeud("LTXVPreprocess", {"image": ["img", 0]}, [18]),
         "pos": noeud("CLIPTextEncode", {"clip": ["clip", 0]}, [e["prompt"]]),
         "neg": noeud("CLIPTextEncode", {"clip": ["clip", 0]}, [NEG]),
         "cond": noeud("LTXVConditioning", {"positive": ["pos", 0], "negative": ["neg", 0]}, [24]),
         "vide": noeud("EmptyLTXVLatentVideo", {}, [w // 2, h // 2, n, 1]),
         "dep1": noeud("LTXVImgToVideoInplace", {"vae": ["vae", 0], "image": ["pre", 0], "latent": ["vide", 0]}, [0.7, False]),
         "sonvide": noeud("LTXVEmptyLatentAudio", {"audio_vae": ["avae", 0]}, [n, 24, 1]),
         "av1": noeud("LTXVConcatAVLatent", {"video_latent": ["dep1", 0], "audio_latent": ["sonvide", 0]}, []),
         "guide1": noeud("LTXVDualCFGGuider", {"model": ["unet", 0], "positive": ["cond", 0], "negative": ["cond", 1]}, [1, 1]),
         "sig1": noeud("ManualSigmas", {}, ["1.0, 0.99375, 0.9875, 0.98125, 0.975, 0.909375, 0.725, 0.421875, 0.0"]),
         "ech": noeud("KSamplerSelect", {}, ["euler_ancestral"]),
         "bruit1": noeud("RandomNoise", {}, [int(e.get("graine", 42))]),
         "calc1": noeud("SamplerCustomAdvanced", {"noise": ["bruit1", 0], "guider": ["guide1", 0], "sampler": ["ech", 0], "sigmas": ["sig1", 0], "latent_image": ["av1", 0]}, []),
         "sep1": noeud("LTXVSeparateAVLatent", {"av_latent": ["calc1", 0]}, []),
         "grand": noeud("LTXVLatentUpsampler", {"samples": ["sep1", 0], "upscale_model": ["agr", 0], "vae": ["vae", 0]}, []),
         "dep2": noeud("LTXVImgToVideoInplace", {"vae": ["vae", 0], "image": ["pre", 0], "latent": ["grand", 0]}, [1.0, False]),
         "av2": noeud("LTXVConcatAVLatent", {"video_latent": ["dep2", 0], "audio_latent": ["sep1", 1]}, []),
         "sig2": noeud("ManualSigmas", {}, ["0.85, 0.7250, 0.4219, 0.0"]),
         "bruit2": noeud("RandomNoise", {}, [42]),
         "calc2": noeud("SamplerCustomAdvanced", {"noise": ["bruit2", 0], "guider": ["guide1", 0], "sampler": ["ech", 0], "sigmas": ["sig2", 0], "latent_image": ["av2", 0]}, []),
         "sep2": noeud("LTXVSeparateAVLatent", {"av_latent": ["calc2", 0]}, []),
         "dec": noeud("VAEDecodeTiled", {"samples": ["sep2", 0], "vae": ["vae", 0]}, [512, 64, 64, 16]),
         "son": noeud("LTXVAudioVAEDecode", {"samples": ["sep2", 1], "audio_vae": ["avae", 0]}, []),
         "video": noeud("CreateVideo", {"images": ["dec", 0], "audio": ["son", 0]}, [24, 8, "sRGB", "auto", "none"]),
         "sortie": {"class_type": "SaveVideo", "inputs": {"video": ["video", 0], "filename_prefix": f"girls_ai_labo/{e['nom']}"} | SORTIES[sortie]}}
    return g
durees = []
for e in json.load(open(f"{IN}/essais.json")):
    shutil.copy(f"{IN}/{e['image']}", f"/workspace/runpod-slim/ComfyUI/input/girls_ai_labo_{e['image']}")
    t = time.time()
    try:
        for k in range(len(SORTIES)):  # l'enregistrement de la video a plusieurs ecritures possibles : le calcul reste en memoire, seul ce noeud est rejoue
            try:
                pid = post("/prompt", {"prompt": graphe(e, f"girls_ai_labo_{e['image']}", k), "client_id": uuid.uuid4().hex})["prompt_id"]
            except urllib.error.HTTPError:
                if k + 1 < len(SORTIES):
                    continue
                raise
            while True:
                time.sleep(5)
                h = get(f"/history/{pid}").get(pid)
                if h and (h.get("status") or {}).get("completed") is not None or h and h.get("outputs"):
                    break
                if time.time() - t > 2400:
                    raise RuntimeError("delai depasse")
            st = h.get("status") or {}
            if st.get("status_str") != "error":
                break
            msg = [m for m in st.get("messages") or [] if m and m[0] == "execution_error"]
            if not (msg and msg[-1][1].get("node_id") == "sortie" and k + 1 < len(SORTIES)):
                raise RuntimeError(json.dumps(msg[-1][1] if msg else st)[:700])
        fait = False
        for o in (h.get("outputs") or {}).values():
            for k in o.values():
                for f in k if isinstance(k, list) else []:
                    if isinstance(f, dict) and str(f.get("filename", "")).endswith((".mp4", ".webm", ".mkv")):
                        src = os.path.join("/workspace/runpod-slim/ComfyUI/output", f.get("subfolder", ""), f["filename"])
                        shutil.move(src, f"{OUT}/{e['nom']}{os.path.splitext(src)[1]}"); fait = True
        d = round(time.time() - t)
        durees.append(f"{e['nom']} : {d} s, distille deux passes, {e.get('largeur', 704)}x{e.get('hauteur', 1280)}, {e.get('secondes', 5)} s de video, fichier {'oui' if fait else 'NON'}")
        print(f"LABO: {durees[-1]}", flush=True)
    except Exception as x:
        durees.append(f"{e['nom']} : ECHEC {str(x)[:500]}")
        print(f"LABO: {durees[-1]}", flush=True)
    finally:
        try: os.remove(f"/workspace/runpod-slim/ComfyUI/input/girls_ai_labo_{e['image']}")
        except OSError: pass
open(f"{OUT}/durees.txt", "w").write("\n".join(durees) + "\n")
PY
python3 $LABO_TMP/essai.py
R=$?
nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader > $OUT/memoire.txt
rmdir $C/output/girls_ai_labo 2>/dev/null
exit $R
