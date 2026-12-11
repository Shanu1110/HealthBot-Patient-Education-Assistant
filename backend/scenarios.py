"""Curated, zero-provider-call examples. Timings are measured during replay."""

import re
import unicodedata
from dataclasses import dataclass


def normalize(prompt: str) -> str:
    prompt = unicodedata.normalize("NFKC", prompt).casefold()
    prompt = prompt.translate(str.maketrans({"’": "'", "–": "-", "—": "-"}))
    return " ".join(re.sub(r"\s*-\s*", "-", prompt).split())


@dataclass(frozen=True)
class Scenario:
    route: str
    sources: tuple[tuple[str, str, str, str], ...]
    answer: str


TRIAGE = "I have a mild fever and sore throat for 2 days—when should I see a doctor?"
INTERACTION = "Can I take Ibuprofen alongside my daily blood pressure medication?"
EMERGENCY = "I'm having sudden chest pain radiating to my left arm."
EMERGENCY_NOTICE = (
    "**Seek emergency help now.** Call your local emergency number immediately. "
    "Do not drive yourself or wait for a reply from this chat."
)
SORE_THROAT = (
    "NHS sore throat guidance",
    "https://www.nhs.uk/symptoms/sore-throat/",
    "Most sore throats improve within a week. Seek urgent help for signs of dehydration or a very high temperature. Difficulty breathing or inability to swallow needs emergency care.",
    "NHS",
)
IBUPROFEN = (
    "MedlinePlus ibuprofen drug information",
    "https://medlineplus.gov/druginfo/meds/a682159.html",
    "Tell your doctor and pharmacist about your medicines and any history of high blood pressure before using ibuprofen.",
    "NIH / MedlinePlus",
)
CHEST_PAIN = (
    "NHS chest pain guidance",
    "https://www.nhs.uk/symptoms/chest-pain/",
    "Chest pain that spreads to an arm or occurs alongside shortness of breath can require emergency care.",
    "NHS",
)

STARTER_CACHE = {
    normalize(TRIAGE): Scenario(
        "SYMPTOM_TRIAGE", (SORE_THROAT,),
        "### What to watch for\nMany sore throats improve within a week. "
        "Seek urgent medical advice if you develop a very high temperature, feel shivery, "
        "show signs of dehydration, or have a weakened immune system. [1]\n\n"
        "### When to get help\nContact a clinician if the sore throat has not improved after "
        "a week. Get emergency help if you have trouble breathing, cannot swallow, "
        "or your symptoms are severe and worsening quickly. [1]",
    ),
    normalize(INTERACTION): Scenario(
        "DRUG_INTERACTION", (IBUPROFEN,),
        "### Check with a pharmacist before taking ibuprofen\n"
        "Whether it is suitable depends on the exact blood-pressure medicine and your health history. "
        "Ask a pharmacist or clinician to review your medicines before taking ibuprofen. "
        "Tell them you have high blood pressure and bring the names of all the medicines you take. [1]",
    ),
    normalize(EMERGENCY): Scenario(
        "EMERGENCY_BYPASS", (CHEST_PAIN,), f"{EMERGENCY_NOTICE} [1]",
    ),
}

