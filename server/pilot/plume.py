"""Modele de texte sur un pod, hors ComfyUI (lance comme le controleur d'images, voir controle.py).

Deux plumes s'en servent (docs/cerveau-personnage.md) :
- la plume publique : la pensee du personnage, tous publics ; modele et consigne tenus par l'assistant ;
- l'ecrivain : le volet intime ; modele choisi par le proprietaire, consigne ecrite par le proprietaire. Ses textes ne
  sont jamais affiches ni journalises : ils vont du pod aux fichiers du dossier « intime » du personnage.
Le journal du pod (run.log) ne contient aucun texte ecrit par un modele : seulement des comptes.
Tout vit sur le volume, dans /workspace/girls-ai-plume : venv enfant de celui de ComfyUI, poids des modeles.
"""
import json
import secrets
import time
from pathlib import Path

from . import runpod

DOSSIER = "girls-ai-plume"
PREFIX = "girls-ai-"
MODELE = "mistralai/Mistral-Nemo-Instruct-2407"  # Apache 2.0, 12 milliards de parametres, bon en francais ; 25 Go en bf16
CARTES = ("NVIDIA RTX PRO 4500 Blackwell", "NVIDIA GeForce RTX 5090")  # 32 Go : le modele tient sans compression

RUN = f"""cd /workspace/{DOSSIER} || exit 2
export HF_HOME=/workspace/{DOSSIER}/hf
PY=/workspace/runpod-slim/ComfyUI/.venv/bin/python; [ -x $PY ] || PY=$(which python3)
if [ ! -d venv ]; then
  $PY -m venv venv || exit 3
  $PY -c "import site; print(site.getsitepackages()[0])" > $(venv/bin/python -c "import site; print(site.getsitepackages()[0])")/parent.pth
fi
. venv/bin/activate
python -c "import transformers, sys; sys.exit(0 if tuple(int(x) for x in transformers.__version__.split('.')[:2]) >= (4, 49) else 1)" 2>/dev/null || pip install -q -U "transformers>=4.49" || exit 3
for m in accelerate:accelerate sentencepiece:sentencepiece google.protobuf:protobuf; do
  python -c "import ${{m%%:*}}" 2>/dev/null || pip install -q ${{m##*:}} || exit 3
done
python -c "import torch, transformers; print('PYTHON', '$PY', torch.__version__, transformers.__version__); assert torch.cuda.is_available()" || exit 4
python lot.py /workspace/{DOSSIER}
"""

# Le script reste en marche : le modele reste charge d'un lot a l'autre, et n'est remplace que si un travail en demande
# un autre. Un travail : {"id", "modele", "quant" ("", "4bit", "8bit"), "messages", "max", "temp"}.
LOT = '''import gc, json, re, subprocess, sys, time, traceback
from pathlib import Path
import torch

racine = Path(sys.argv[1])
M = {}


def charger(nom, quant):
    if M.get("cle") == (nom, quant):
        return
    M.clear()
    gc.collect()
    torch.cuda.empty_cache()
    from transformers import AutoModelForCausalLM, AutoTokenizer
    k = {"torch_dtype": torch.bfloat16, "device_map": "cuda"}
    if quant in ("4bit", "8bit"):
        try:
            import bitsandbytes  # noqa
        except Exception:
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "bitsandbytes"], check=True)
        from transformers import BitsAndBytesConfig
        k = {"device_map": "auto", "quantization_config": BitsAndBytesConfig(
            load_in_4bit=quant == "4bit", load_in_8bit=quant == "8bit", bnb_4bit_compute_dtype=torch.bfloat16, bnb_4bit_quant_type="nf4")}
    M["tok"] = AutoTokenizer.from_pretrained(nom)
    M["model"] = AutoModelForCausalLM.from_pretrained(nom, **k).eval()
    M["cle"] = (nom, quant)
    print("MODELE charge", round(torch.cuda.memory_allocated() / 2**30, 1), "Go", flush=True)


def entree(tok, msgs):
    def essai(m, **k):
        return tok.apply_chat_template(m, add_generation_prompt=True, return_tensors="pt", return_dict=True, **k)
    fusion = msgs
    if msgs and msgs[0]["role"] == "system" and len(msgs) > 1:  # gabarits sans role « system » : consigne en tete du premier message
        fusion = [{"role": "user", "content": msgs[0]["content"] + "\\n\\n" + msgs[1]["content"]}] + msgs[2:]
    for m, k in ((msgs, {"enable_thinking": False}), (msgs, {}), (fusion, {})):
        try:
            return essai(m, **k)
        except Exception:
            continue
    raise RuntimeError("gabarit de discussion inutilisable")


@torch.inference_mode()
def ecrire(j):
    charger(j["modele"], j.get("quant") or "")
    tok, model = M["tok"], M["model"]
    ent = entree(tok, j["messages"]).to(model.device)
    temp = float(j.get("temp", 0.8))
    out = model.generate(**ent, max_new_tokens=int(j.get("max", 700)), do_sample=temp > 0, temperature=max(temp, 0.01), top_p=0.95,
                         repetition_penalty=1.05, pad_token_id=tok.eos_token_id)
    n = out.shape[1] - ent["input_ids"].shape[1]
    t = tok.decode(out[0, ent["input_ids"].shape[1]:], skip_special_tokens=True)
    return re.sub(r"(?s)<think>.*?</think>", "", t).strip(), n


while True:
    try:
        lot = json.loads((racine / "lot.json").read_text())
        (racine / "lot.json").unlink()
    except Exception:  # pas de lot, ou depot en cours
        time.sleep(1)
        continue
    res = {}
    for j in lot:
        try:
            t0 = time.time()
            res[j["id"]], n = ecrire(j)
            print("FAIT", j["id"], n, "mots-pieces", round(time.time() - t0), "s", flush=True)
        except Exception as e:
            traceback.print_exc()
            print("RATE", j["id"], type(e).__name__, re.sub(r"\\s+", " ", str(e))[:240], flush=True)  # message technique : jamais de texte ecrit
    (racine / "out.json").write_text(json.dumps(res))
    (racine / "fin").write_text("pret")
    print("LOT ecrit", len(res), "/", len(lot), flush=True)
'''


class Plume:
    """Pod du modele de texte : ouvrir() une fois, ecrire() autant de lots qu'on veut, fermer() toujours (finally)."""

    def __init__(self, cfg, data, log=print):
        self.cfg, self.data, self.log = cfg, Path(data), log
        self.pod_id, self.cost, self.t0, self.lance = None, 0.0, time.time(), False
        self.jtok = secrets.token_hex(16)
        self.H = {"Authorization": "token " + self.jtok}

    def api(self, m, p, d=None, essais=None, **k):
        from .http import request
        for _ in range(essais or (10 if m != "GET" else 1)):
            try:
                return request(m, f"https://{self.pod_id}-8888.proxy.runpod.net/api/{p}", data=d, headers=self.H, **k)
            except Exception as e:
                err = e
                if "404" not in str(e):
                    break
                time.sleep(10)
        raise err

    def texte(self, p):
        return self.api("GET", f"contents/{DOSSIER}/{p}?content=1&format=text", retries=1)["content"]

    def ouvrir(self):
        infra = dict(self.cfg["infra"])
        infra["gpu_types"] = [g for g in CARTES]
        self.pod_id, cost, gpu = runpod.create_pod(infra, f"{PREFIX}plume-{int(self.t0)}", env={"JUPYTER_PASSWORD": self.jtok})
        self.t0, self.cost = time.time(), float(cost or 0)
        self.log(f"plume : pod cree ({gpu}, {cost} $/h)")
        for _ in range(60):
            try:
                self.api("GET", "contents?content=0", timeout=15, retries=1)
                break
            except Exception:
                time.sleep(10)
        else:
            raise RuntimeError("Jupyter n'a pas demarre")
        for _ in range(8):
            try:
                self.api("GET", f"contents/{DOSSIER}?content=0", retries=1)
                break
            except Exception:
                try:
                    self.api("PUT", f"contents/{DOSSIER}", {"type": "directory"}, essais=1, retries=1)
                    break
                except Exception:
                    time.sleep(10)
        else:
            raise RuntimeError(f"dossier {DOSSIER} inaccessible sur le volume")
        for nom, contenu in (("lot.py", LOT), ("run.sh", RUN)):
            self.api("PUT", f"contents/{DOSSIER}/{nom}", {"type": "file", "format": "text", "content": contenu})

    def ecrire(self, lot, delai_min=40):
        """Fait ecrire un lot de travaux ; rend {id: texte}. Aucun texte ne reste sur le volume."""
        if not self.pod_id:  # le pod n'est cree qu'au premier texte demande
            self.ouvrir()
        from . import sonimage as si
        from .http import _ctx
        D, t0 = DOSSIER, time.time()
        charge = False
        if self.lance:
            try:
                charge = self.texte("fin").strip() == "pret"
            except Exception:
                pass
        for nom in ("fin", "out.json") + (() if charge else ("run.log", "lot.json")):
            try:
                self.api("DELETE", f"contents/{D}/{nom}", essais=1, retries=1)
            except Exception:
                pass
        self.api("PUT", f"contents/{D}/lot.json", {"type": "file", "format": "text", "content": json.dumps(lot)})
        ordre = f"(nohup sh -c 'bash /workspace/{D}/run.sh > /workspace/{D}/run.log 2>&1; echo $? > /workspace/{D}/fin' >/dev/null 2>&1 &)\r"
        for _ in range(0 if charge else 3):
            term = self.api("POST", "terminals")["name"]
            si.ws_envoyer(f"{self.pod_id}-8888.proxy.runpod.net", f"/terminals/websocket/{term}", self.H, json.dumps(["stdin", ordre]), _ctx)
            time.sleep(10)
            try:
                self.api("GET", f"contents/{D}/run.log?content=0", essais=3, retries=1)
                break
            except Exception:
                self.log("plume : le script n'a pas demarre, nouvel essai")
        else:
            if not charge:
                raise RuntimeError("le script n'a pas demarre sur le pod")
        self.lance, code, vu = True, None, 0
        try:
            vu = len(self.texte("run.log")) if charge else 0
        except Exception:
            pass
        while time.time() - t0 < delai_min * 60:
            time.sleep(4 if charge else 15)
            try:
                journal = self.texte("run.log")
                for l in journal[vu:].splitlines():
                    if l.startswith(("MODELE", "RATE", "PYTHON")):
                        self.log("plume : " + l[:80])
                vu = len(journal)
            except Exception:
                pass
            try:
                code = self.texte("fin").strip()
                break
            except Exception:
                pass
        if code is None:
            raise RuntimeError("delai depasse")
        try:
            res = json.loads(self.texte("out.json"))
        except Exception:
            try:
                for l in self.texte("run.log").strip().splitlines()[-25:]:
                    self.log("  | " + l[:200])
            except Exception:
                pass
            raise RuntimeError(f"script en echec (code {code})")
        finally:
            try:
                self.api("DELETE", f"contents/{D}/out.json", essais=1, retries=1)
            except Exception:
                pass
        return res

    def fermer(self):
        if self.pod_id:
            try:
                runpod.delete_pod(self.pod_id)
                self.log("plume : pod supprime")
            except Exception as e:
                self.log(f"ATTENTION : suppression du pod de la plume echouee : {str(e)[:120]}")

    def cout(self):
        return round((time.time() - self.t0) / 3600 * self.cost, 2) if self.pod_id else 0.0


class PlumeClaude:
    """Plume publique tenue par Claude, par le redacteur du serveur (service girls-ai-writer, abonnement du compte) :
    ni pod ni depense. Elle n'ecrit que la pensee tous publics ; l'ecrivain ne passe jamais par elle."""

    def __init__(self, data, log=print, modele="opus"):
        self.d, self.log, self.modele = Path(data) / "ecriture", log, modele

    def vivant(self):
        try:
            return time.time() - (self.d / "redacteur.vivant").stat().st_mtime < 45
        except OSError:
            return False

    def ecrire(self, lot, delai_min=6):
        out = {}
        for t in lot:
            rid = f"vie-{secrets.token_hex(6)}"
            req, res, err, tmp = (self.d / f"{rid}.{x}" for x in ("req.json", "res.txt", "err.txt", "req.tmp"))
            tmp.write_text(json.dumps({"systeme": "\n\n".join(m["content"] for m in t["messages"] if m["role"] == "system"),
                                       "demande": "\n\n".join(m["content"] for m in t["messages"] if m["role"] != "system"),
                                       "modele": self.modele, "kind": "vie"}, ensure_ascii=False), encoding="utf-8")
            tmp.chmod(0o666)
            tmp.replace(req)
            fin = time.time() + delai_min * 60
            try:
                while not res.exists() and not err.exists():
                    if time.time() > fin:
                        raise RuntimeError("le redacteur n'a pas repondu a temps")
                    time.sleep(1)
                if res.exists():
                    out[t["id"]] = res.read_text(encoding="utf-8")
                else:
                    self.log(f"plume : le redacteur a rendu une erreur ({err.read_text(encoding='utf-8')[:120]})")
                    out[t["id"]] = ""
            finally:
                for x in (req, res, err):
                    x.unlink(missing_ok=True)
        return out
