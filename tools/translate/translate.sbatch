#!/bin/bash
# Machine drafts of FINline's texts on one H100 (ASU Sol, htc partition). Nothing runs on the login node:
# copy translate.py, messages.json and fl_i18n.py (a copy of finline/i18n.py) to /scratch/$USER/finline-tr,
# then:  sbatch translate.sbatch
#SBATCH -A grp_jadriazo
#SBATCH -p htc
#SBATCH -t 2:00:00
#SBATCH -c 8
#SBATCH --mem=128G
#SBATCH --gres=gpu:h100:1
#SBATCH -J tl-finline-tr
#SBATCH -o /scratch/%u/finline-tr/logs/%x_%j.out
set -euo pipefail
export HF_HOME=/scratch/$USER/hf
export HF_HUB_OFFLINE=1   # the model and GlotLID are already downloaded
cd /scratch/$USER/finline-tr
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
/scratch/$USER/tibeb-lang/venv/bin/python translate.py \
	--messages messages.json --i18n fl_i18n.py \
	--model "${MODEL:-google/gemma-4-31B-it}" --langs "${LANGS:-om,ti,so}" --out "${OUT:-out}" \
	--candidates "${CANDIDATES:-3}" ${BASELINE:+--baseline "$BASELINE"}
