#!/bin/bash
# Mesure du pod et du volume avant d'essayer un nouveau modele : place, version de ComfyUI, prise en charge, debit. Ne modifie rien.
R=$OUT/reconnaissance.txt
{
echo "== carte"; nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
echo "== disques"; df -BG --output=target,size,used,avail /workspace / | sed 1d
echo "== racine du volume"; ls /workspace | head -40
C=$(ls -d /workspace/ComfyUI /workspace/runpod-slim/ComfyUI /workspace/comfyui 2>/dev/null | head -1)
echo "== ComfyUI : $C"
cat $C/comfyui_version.py 2>/dev/null | tail -2
git -C $C log -1 --format='%h %cd' --date=short 2>/dev/null
echo "== prise en charge dans le code"
for m in minimax h3 "ltx" ltxav gemma qwen3; do echo "$m : $(grep -rli "$m" $C/comfy $C/comfy_extras 2>/dev/null | wc -l) fichier(s)"; done
ls $C/comfy/ldm 2>/dev/null | tr '\n' ' '; echo
echo "== python"; PY=$(ls $C/venv/bin/python $C/.venv/bin/python /workspace/venv/bin/python 2>/dev/null | head -1); echo "venv : $PY"
${PY:-python3} -c "import torch, sys; print('torch', torch.__version__, 'python', sys.version.split()[0])" 2>&1 | tail -1
echo "== dossiers du volume (Go)"; timeout 400 du -s -BG /workspace/* 2>/dev/null | sort -rn | head -25
echo "== modeles de ComfyUI (Go)"; timeout 200 du -s -BG $C/models/* 2>/dev/null | sort -rn | head -15
echo "== train_models"; find /workspace/train_models -type f -size +100M -printf '%s %p\n' 2>/dev/null | awk '{printf "%.1f Go %s\n", $1/1e9, $2}'
echo "== debit Hugging Face (2 Go)"; curl -s -L -r 0-1999999999 -o /dev/null -w '%{speed_download} octets/s\n' https://huggingface.co/Comfy-Org/MiniMax-H3/resolve/main/diffusion_models/minimax_h3_fl2va_pruned_fp8_scaled.safetensors
} > $R 2>&1
echo "LABO: reconnaissance ecrite"
