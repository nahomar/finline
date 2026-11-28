"""Machine drafts of FINline's texts in Afaan Oromoo, Tigrinya and Somali, made with an open model.

It runs as a Slurm job on one GPU (translate.sbatch), the way Singapore and India do it:
  1. a glossary first, so the same thing gets the same word everywhere;
  2. a draft of every text, with the glossary, the blanks and the phone-screen limit in the prompt;
  3. three candidates per text (one greedy, two sampled); FINline's own checks (blanks, lines, screen
     length: finline.i18n.problem) and GlotLID's language check; one retry that names the problem;
  4. each candidate translated back into English, and the model, reading English where it is strongest,
     judges whether the meaning survived; the best candidate wins. A draft whose meaning changed is not
     used, even in the demo.

Drafts appear in the demo only. A native speaker approves each one, through the translation sheet,
before any real borrower sees it.

    python translate.py --messages messages.json --i18n fl_i18n.py --model google/gemma-4-31B-it --out out
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import time
from datetime import date
from pathlib import Path

import torch
from transformers import AutoTokenizer

LANGS = {
    "om": ("Afaan Oromoo", "Latin script (Qubee), as spoken in Oromia, Ethiopia", {"gaz_Latn", "orm_Latn", "hae_Latn"}),
    "ti": ("Tigrinya", "Ge'ez (Ethiopic) script, as written in Tigray, Ethiopia", {"tir_Ethi"}),
    "so": ("Somali", "Latin script, as spoken in the Somali Region of Ethiopia", {"som_Latn"}),
}
TERMS = ["loan", "lender", "bank", "microfinance institution", "repay", "repayment record", "credit score",
         "consent (permission to look at your record)", "agree", "refuse", "lock my record", "unlock",
         "correction request (dispute)", "complaint", "PIN", "one-time code", "Fayda ID number", "late payment",
         "on time", "mobile wallet", "text message (SMS)", "guarantor", "group loan", "settings", "language",
         "Lock my record", "Unlock my record", "Fraud alert", "See my record", "Your language is saved"]
KEEP = "FINline, Fayda, PIN, telebirr, birr, SMS"
BLANK = re.compile(r"{(\w+)}")


class Model:
    def __init__(self, name: str, batch: int):
        self.name, self.batch = name, batch
        self.tok = AutoTokenizer.from_pretrained(name)
        self.tok.padding_side = "left"
        if self.tok.pad_token is None:
            self.tok.pad_token = self.tok.eos_token
        try:
            from transformers import AutoModelForImageTextToText as Auto
            self.model = Auto.from_pretrained(name, dtype=torch.bfloat16, device_map="auto")
        except (ValueError, ImportError):
            from transformers import AutoModelForCausalLM
            self.model = AutoModelForCausalLM.from_pretrained(name, dtype=torch.bfloat16, device_map="auto")
        self.model.eval()

    def prompt(self, messages: list[dict]) -> str:
        try:
            return self.tok.apply_chat_template(messages, add_generation_prompt=True, tokenize=False, enable_thinking=False)
        except TypeError:
            return self.tok.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)

    @torch.no_grad()
    def generate(self, conversations: list[list[dict]], max_new_tokens: int, sample: bool = False) -> list[str]:
        out: list[str] = []
        extra = {"do_sample": True, "temperature": 0.8, "top_p": 0.95} if sample else {"do_sample": False}
        for i in range(0, len(conversations), self.batch):
            texts = [self.prompt(c) for c in conversations[i:i + self.batch]]
            enc = self.tok(texts, return_tensors="pt", padding=True, add_special_tokens=False).to(self.model.device)
            gen = self.model.generate(**enc, max_new_tokens=max_new_tokens, pad_token_id=self.tok.pad_token_id, **extra)
            out += [self.tok.decode(row, skip_special_tokens=True).strip() for row in gen[:, enc["input_ids"].shape[1]:]]
        return out


def clean(text: str, name: str) -> str:
    text = text.strip()
    text = re.sub(r"^```\w*\n?|\n?```$", "", text).strip()
    text = text.replace("<<<", "").replace(">>>", "").strip()
    for prefix in (f"{name}:", "Translation:", "English:"):
        if text.lower().startswith(prefix.lower()):
            text = text[len(prefix):].strip()
    if len(text) > 1 and text[0] == text[-1] and text[0] in "\"'“”":
        text = text[1:-1].strip()
    return text


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--messages", default="messages.json")
    ap.add_argument("--i18n", default="fl_i18n.py")
    ap.add_argument("--model", default="google/gemma-4-31B-it")
    ap.add_argument("--langs", default="om,ti,so")
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--out", default="out")
    ap.add_argument("--candidates", type=int, default=3)
    ap.add_argument("--baseline", default="", help="a folder of earlier drafts to grade with the same meaning check")
    a = ap.parse_args()

    spec = importlib.util.spec_from_file_location("fl_i18n", a.i18n)
    i18n = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(i18n)                       # FINline's own checks: blanks, lines, screen limits
    messages = json.loads(Path(a.messages).read_text(encoding="utf-8"))
    messages.sort(key=lambda m: len(m["en"]))           # similar lengths in one batch
    out = Path(a.out)
    (out / "drafts").mkdir(parents=True, exist_ok=True)

    import fasttext
    import sacrebleu
    from huggingface_hub import hf_hub_download
    lid = fasttext.load_model(hf_hub_download("cis-lmu/glotlid", "model_v4.bin"))

    def language(text: str) -> str | None:
        bare = BLANK.sub(" ", text)
        for word in KEEP.split(", "):
            bare = bare.replace(word, " ")
        if len(re.findall(r"\w", bare)) < 20:
            return None                                 # too short to tell
        return lid.predict(bare.replace("\n", " "))[0][0].replace("__label__", "")

    t0 = time.time()
    model = Model(a.model, a.batch)
    print(f"model loaded in {time.time() - t0:.0f} s", flush=True)

    for lang in a.langs.split(","):
        name, script, accept = LANGS[lang]
        # 1. glossary
        ask = (f"You are an experienced translator for banks and mobile money in Ethiopia. For each English term, "
               f"give the plain, everyday {name} word or short phrase that bank and telebirr customers in Ethiopia "
               f"understand. Write {name} in {script}. Answer with one line per term, exactly in the form "
               f"`English term = translation`, and nothing else.\n\n" + "\n".join(TERMS))
        raw = model.generate([[{"role": "user", "content": ask}]], 900)[0]
        glossary = {}
        for line in raw.splitlines():
            if "=" in line:
                en, tr = (x.strip(" -*`") for x in line.split("=", 1))
                if en and tr:
                    glossary[en] = tr
        (out / f"glossary_{lang}.json").write_text(json.dumps(glossary, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{lang}: glossary of {len(glossary)} terms", flush=True)
        terms = "\n".join(f"  {k} = {v}" for k, v in glossary.items())

        def conversation(m: dict) -> list[dict]:
            blanks = ", ".join("{" + b + "}" for b in m["blanks"]) or "none"
            rules = [f"- Translate the meaning plainly, for a reader with little schooling. Short sentences.",
                     f"- Copy every placeholder in curly braces exactly as written, untranslated: {blanks}. Add no others.",
                     "- Keep line breaks, numbers and menu numbers such as \"1.\" exactly where they are.",
                     f"- Leave these words unchanged: {KEEP}."]
            if m["kind"] == "screen":
                limit = i18n.SCREEN_OTHER if lang == "ti" else i18n.SCREEN_LATIN
                extra = sum(len(str(i18n.SAMPLE.get(b, "x"))) - len(b) - 2 for b in m["blanks"])
                rules.append(f"- This is a basic-phone menu screen: the whole text must be at most {limit - extra} characters.")
            if m["kind"] == "sms":
                rules.append("- This is a text message: keep it short.")
            text = (f"You translate the messages of FINline, a service in Ethiopia that lets a person decide which "
                    f"lenders may see their loan repayment record, into {name} ({script}).\n\nRules:\n"
                    + "\n".join(rules) + f"\n\nUse these terms:\n{terms}\n\n")
            if lang == "ti" and m.get("am"):
                text += f"An Amharic draft of the same text, for reference only:\n<<<\n{m['am']}\n>>>\n\n"
            text += f"English text:\n<<<\n{m['en']}\n>>>\n\nWrite only the {name} translation, with nothing before or after it."
            return [{"role": "user", "content": text}]

        def tokens(batch: list[dict]) -> int:
            return min(800, 60 + 2 * max(len(m["en"]) for m in batch))

        def judge(m: dict, text: str) -> str | None:
            why = i18n.problem(m["key"], text)
            if why:
                return why
            got = language(text)
            if got is not None and got not in accept:
                return f"the text is not in {name} (it reads as {got})"
            return None

        def same_meaning(pairs: list[tuple[str, str]]) -> list[bool]:
            convs = [[{"role": "user", "content":
                       "Two short English texts from a phone service in Ethiopia. Text A is the original. Text B was "
                       "translated into another language and back. Would a customer understand B the same way as A, "
                       "and choose the same thing from each numbered option? Ignore small wording differences. "
                       "Answer only YES or NO.\n\nText A:\n<<<\n" + en + "\n>>>\n\nText B:\n<<<\n" + back + "\n>>>"}]
                     for en, back in pairs]
            return [o.strip().upper().startswith("YES") for o in model.generate(convs, 4)]

        def back_to_english(texts: list[str]) -> list[str]:
            convs = [[{"role": "user", "content": f"Translate this {name} text into English. Copy placeholders in curly "
                                                  f"braces unchanged. Write only the English.\n<<<\n{x}\n>>>"}] for x in texts]
            return [clean(x, "English") for x in model.generate(convs, 700)]

        if a.baseline:
            old = json.loads((Path(a.baseline) / f"{lang}.json").read_text(encoding="utf-8"))
            keys = [m["key"] for m in messages if m["key"] in old]
            verdict = same_meaning([(next(x["en"] for x in messages if x["key"] == k), old[k]["back_to_english"]) for k in keys])
            ok = sum(1 for k, v in zip(keys, verdict) if v and old[k]["usable"])
            print(f"{lang}: earlier drafts: {ok} of {len(keys)} pass the checks and keep their meaning", flush=True)

        # 2. candidates: one greedy, the rest sampled
        candidates: dict[str, list[str]] = {m["key"]: [] for m in messages}
        for r in range(a.candidates):
            torch.manual_seed(1000 + r)
            for i in range(0, len(messages), a.batch):
                chunk = messages[i:i + a.batch]
                for m, text in zip(chunk, model.generate([conversation(m) for m in chunk], tokens(chunk), sample=r > 0)):
                    if clean(text, name) not in candidates[m["key"]]:
                        candidates[m["key"]].append(clean(text, name))
        # 3. a retry, naming the problem, where no candidate passes the checks
        failing = [(m, judge(m, candidates[m["key"]][0])) for m in messages
                   if all(judge(m, c) for c in candidates[m["key"]])]
        print(f"{lang}: {len(failing)} of {len(messages)} texts had no candidate passing the checks; retrying", flush=True)
        for i in range(0, len(failing), a.batch):
            chunk = failing[i:i + a.batch]
            convs = [conversation(m) + [{"role": "assistant", "content": candidates[m["key"]][0]},
                                        {"role": "user", "content": f"Problem: {why}. Write a corrected {name} translation only."}]
                     for m, why in chunk]
            for (m, _), text in zip(chunk, model.generate(convs, tokens([m for m, _ in chunk]))):
                candidates[m["key"]].append(clean(text, name))

        # 4. back into English, the meaning check, and the best candidate
        by_key = {m["key"]: m for m in messages}
        flat = [(k, c) for k, cs in candidates.items() for c in cs if judge(by_key[k], c) is None]
        backs = back_to_english([c for _, c in flat])
        verdicts = same_meaning([(by_key[k]["en"], b) for (k, _), b in zip(flat, backs)])
        scored: dict[str, list] = {}
        for (k, c), b, v in zip(flat, backs, verdicts):
            chrf = round(sacrebleu.sentence_chrf(b, [by_key[k]["en"]]).score, 1)
            scored.setdefault(k, []).append((v, chrf, c, b))

        result, usable = {}, 0
        for m in messages:
            k = m["key"]
            if k in scored:
                v, chrf, text, back = max(scored[k], key=lambda x: (x[0], x[1]))
            else:
                text = candidates[k][-1]
                v, chrf, back = False, 0.0, ""
            why = i18n.problem(k, text)
            got = language(text)
            ok = why is None and (got is None or got in accept) and v
            usable += ok
            result[k] = {"text": text, "back_to_english": back, "chrf_back_to_english": chrf, "meaning_kept": v,
                         "candidates": len(candidates[k]), "language_found": got, "problem": why, "usable": ok,
                         "model": a.model, "made": date.today().isoformat(), "approved": False}
        (out / "drafts" / f"{lang}.json").write_text(json.dumps(result, ensure_ascii=False, indent=1, sort_keys=True),
                                                     encoding="utf-8")
        print(f"{lang}: {usable} of {len(messages)} pass the checks and keep their meaning; "
              f"{time.time() - t0:.0f} s so far", flush=True)


if __name__ == "__main__":
    main()
