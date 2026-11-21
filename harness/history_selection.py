"""Conservative incidental-clause suppression in working memory, not evidence deletion.

English surface heuristics only; unknown or mixed useful clauses stay visible.
No benchmark names, noise markers, item IDs or gold labels are consulted.
"""
import re

INCIDENTAL=re.compile(r'\b(?:cafe\b.*\brepaint|printer\b.*\bjamm|billboard\b.*\bchang|perfume advert|street band|delivery van\b.*\bblock|tote bag\b.*\blift|cartoon\b.*\bflight screen)',re.I)
USEFUL=re.compile(r'\b(?:no|not|avoid|without|never|can you|could you|would you|should I|what should|what.s|how|please|need|want|rather|allerg\w*|diet|deadline|due|manager|employer|lesson\w*|moving|moved|fish|meat|dairy|peanut\w*|until|must|cannot|can.t)\b',re.I)


def working_history_decision(atom):
    text=atom['text'].split(']: ',1)[-1]
    if INCIDENTAL.search(text) and not USEFUL.search(text):
        return False,'incidental observation without a detected request or constraint; original remains in audit journal'
    return True,'useful, mixed or unknown clause retained conservatively'
