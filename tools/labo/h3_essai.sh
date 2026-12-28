#!/bin/bash
# Essai de MiniMax H3 (image vers video avec son) sur le disque temporaire du pod : rien ne reste sur le volume.
# Entrees dans $IN : essais.json (liste de {nom, image, prompt, largeur, hauteur, secondes, turbo, graine}) et les images de depart.
# Essai « par references » : un essai qui porte "refs" (liste d'images du personnage, 9 au plus, citees <Picture 1>, <Picture 2>… dans le texte) et,
# facultatif, "ref_video" (video modele du mouvement, 2 a 15 s, citee <Video 1>) et "ref_taille" (match ou max) passe par le modele « ref2va ».
# Sorties dans $OUT : un .mp4 par essai, object_info.json, durees.txt.
C=/workspace/runpod-slim/ComfyUI
B=https://huggingface.co/Comfy-Org/MiniMax-H3/resolve/main
REF=$(grep -c '"refs"' $IN/essais.json)
if [ "$REF" -gt 0 ]; then DM=minimax_h3_ref2va_pruned_int8_convrot; LO=minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16; else DM=minimax_h3_fl2va_pruned_int8_convrot; LO=minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16; fi
F="diffusion_models/$DM.safetensors text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors vae/minimax_h3_video_vae_int8_convrot.safetensors vae/minimax_h3_audio_vae_fp32.safetensors loras/$LO.safetensors"
LIENS=""
menage() { for l in $LIENS; do [ -L "$l" ] && rm -f "$l"; done; }
trap menage EXIT
T0=$(date +%s)
for f in $F; do
  mkdir -p $LABO_TMP/$(dirname $f)
  ( curl -s -L --retry 5 -C - -o $LABO_TMP/$f $B/$f ) &
done
wait
for f in $F; do
  [ -s $LABO_TMP/$f ] || { echo "LABO: ARRET, fichier absent : $f"; exit 3; }
  ln -s $LABO_TMP/$f $C/models/$f && LIENS="$LIENS $C/models/$f"
done
echo "LABO: modeles telecharges en $(( $(date +%s) - T0 )) s ($(du -s -BG $LABO_TMP | cut -f1))"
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
TYPES = ("MiniMaxH3ImageToVideo", "CreateVideo", "SaveVideo", "UNETLoader", "CLIPLoader", "VAELoader", "LoraLoaderModelOnly", "BasicScheduler", "BasicGuider",
         "SamplerCustomAdvanced", "RandomNoise", "KSamplerSelect", "VAEDecode", "VAEDecodeAudio", "LoadImage", "MiniMaxH3ReferenceToVideo", "LoadVideo", "GetVideoComponents")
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
        if isinstance(ty, list) or set(str(ty).split(",")) <= {"INT", "FLOAT", "STRING", "BOOLEAN", "COMBO"}:
            if v:
                inp[nom] = v.pop(0)
    return {"class_type": t, "inputs": inp}
SORTIES = [{"format": "auto", "format.codec": "auto"}, {"format": "mp4", "format.codec": "h264", "format.codec.encoding": "auto"}, {"format": "mp4", "format.codec": "auto"}, {"format": "auto"}]
def graphe(e, image, sortie=0):
    turbo, refs = bool(e.get("turbo", True)), e.get("refs") or []
    n = max(5, round(float(e.get("secondes", 5)) * 24)); n += (5 - n % 17) % 17
    g = {"unet": noeud("UNETLoader", {}, ["minimax_h3_fl2va_pruned_int8_convrot.safetensors", "default"]),
         "clip": noeud("CLIPLoader", {}, ["qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", "minimax", "default"]),
         "vae": noeud("VAELoader", {}, ["minimax_h3_video_vae_int8_convrot.safetensors"]),
         "avae": noeud("VAELoader", {}, ["minimax_h3_audio_vae_fp32.safetensors"]),
         "img": noeud("LoadImage", {}, [image]),
         "i2v": noeud("MiniMaxH3ImageToVideo", {"clip": ["clip", 0], "vae": ["vae", 0], "first_frame": ["img", 0]}, [e["prompt"], int(e.get("largeur", 480)), int(e.get("hauteur", 832)), n]),
         "bruit": noeud("RandomNoise", {}, [int(e.get("graine", 42))]),
         "ech": noeud("KSamplerSelect", {}, ["res_multistep"]),
         "sig": noeud("BasicScheduler", {"model": ["modele", 0]}, ["simple", 8 if turbo else 20, 1.0]),
         "guide": noeud("BasicGuider", {"model": ["modele", 0], "conditioning": ["i2v", 0]}, []),
         "calc": noeud("SamplerCustomAdvanced", {"noise": ["bruit", 0], "guider": ["guide", 0], "sampler": ["ech", 0], "sigmas": ["sig", 0], "latent_image": ["i2v", 1]}, []),
         "dec": noeud("VAEDecode", {"samples": ["calc", 0], "vae": ["vae", 0]}, []),
         "son": noeud("VAEDecodeAudio", {"samples": ["calc", 0], "vae": ["avae", 0]}, []),
         "video": noeud("CreateVideo", {"images": ["dec", 0], "audio": ["son", 0]}, [24, 8, "sRGB", "auto", "none"]),
         "sortie": {"class_type": "SaveVideo", "inputs": {"video": ["video", 0], "filename_prefix": f"girls_ai_labo/{e['nom']}"} | SORTIES[sortie]}}
    g["modele"] = noeud("LoraLoaderModelOnly", {"model": ["unet", 0]}, ["minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors", 1.0]) if turbo else {"class_type": "UNETLoader", "inputs": g["unet"]["inputs"]}
    if refs:  # personnage impose par des images de reference, mouvement par une video modele : autre modele, autre noeud, 4 pas en rapide
        del g["img"]
        liens = {"clip": ["clip", 0], "vae": ["vae", 0], "audio_vae": ["avae", 0]}
        for i, f in enumerate(refs[:9]):
            g[f"ref{i}"] = noeud("LoadImage", {}, [f"girls_ai_labo_{f}"])
            liens[f"ref_images.ref_image_{i}"] = [f"ref{i}", 0]
        if e.get("ref_video"):
            g["rv"] = noeud("LoadVideo", {}, [f"girls_ai_labo_{e['ref_video']}"])
            g["rvc"] = {"class_type": "GetVideoComponents", "inputs": {"video": ["rv", 0]}}
            liens["ref_videos.ref_video_0"] = ["rvc", 0]
        g["i2v"] = noeud("MiniMaxH3ReferenceToVideo", liens, [e["prompt"], int(e.get("largeur", 480)), int(e.get("hauteur", 832)), n, e.get("ref_taille", "match")])
        for k in ("unet", "modele"):
            if g[k]["class_type"] == "UNETLoader":
                g[k]["inputs"] = dict(g[k]["inputs"], unet_name="minimax_h3_ref2va_pruned_int8_convrot.safetensors")
        if turbo:
            g["modele"]["inputs"]["lora_name"] = "minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors"
            g["sig"] = noeud("BasicScheduler", {"model": ["modele", 0]}, ["simple", 4, 1.0])
    return g
durees = []
for e in json.load(open(f"{IN}/essais.json")):
    poses = [e["image"]] if not e.get("refs") else list(e["refs"][:9]) + ([e["ref_video"]] if e.get("ref_video") else [])
    e.setdefault("image", poses[0])
    for f in poses:
        shutil.copy(f"{IN}/{f}", f"/workspace/runpod-slim/ComfyUI/input/girls_ai_labo_{f}")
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
                    if isinstance(f, dict) and f.get("type", "output") == "output" and str(f.get("filename", "")).endswith((".mp4", ".webm", ".mkv")):
                        src = os.path.join("/workspace/runpod-slim/ComfyUI/output", f.get("subfolder", ""), f["filename"])
                        shutil.move(src, f"{OUT}/{e['nom']}{os.path.splitext(src)[1]}"); fait = True
        d = round(time.time() - t)
        durees.append(f"{e['nom']} : {d} s, {('turbo 4 pas' if e.get('refs') else 'turbo 8 pas') if e.get('turbo', True) else '20 pas'}{', ' + str(len(e['refs'][:9])) + ' image(s) de reference' if e.get('refs') else ''}{', video modele' if e.get('ref_video') else ''}, {e.get('largeur', 480)}x{e.get('hauteur', 832)}, {e.get('secondes', 5)} s de video, fichier {'oui' if fait else 'NON'}")
        print(f"LABO: {durees[-1]}", flush=True)
    except Exception as x:
        durees.append(f"{e['nom']} : ECHEC {str(x)[:500]}")
        print(f"LABO: {durees[-1]}", flush=True)
    finally:
        for f in poses:
            try: os.remove(f"/workspace/runpod-slim/ComfyUI/input/girls_ai_labo_{f}")
            except OSError: pass
open(f"{OUT}/durees.txt", "w").write("\n".join(durees) + "\n")
PY
python3 $LABO_TMP/essai.py
R=$?
nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader > $OUT/memoire.txt
rmdir $C/output/girls_ai_labo 2>/dev/null
exit $R
