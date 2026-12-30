"""The quick screen: a declaration inferred from free text by English keywords."""

from __future__ import annotations

from litmusai.models.report import DeclaredFact
from litmusai.models.system import (
    DeploymentContext,
    GenerativeMedia,
    GenerativeMediaSafeguards,
    SubjectPopulation,
    SystemDescription,
    SystemInputs,
    SystemOutputs,
)

_DEFAULT_POPULATION = ["general_public"]
_INFERRED_BLOCKS = ("inputs", "outputs", "deployment_context", "generative_media")


def quickscreen_to_system(describe: str) -> SystemDescription:
    """Build a SystemDescription from free text via keyword inference.

    A PM should be able to run
    `litmus screen --describe "a chatbot for mental health support for teenagers"`
    and get a meaningful verdict in 20 seconds without knowing YAML.
    """
    text = describe.lower()
    minors_words = ("teenager", "teens", "child", "children", "minor", "youth", "kid")

    # Population inference
    populations: list[str] = ["general_public"]
    if any(w in text for w in minors_words):
        populations = ["minors"]
    if (
        any(
            w in text
            for w in ("elderly", "disabled", "disability", "vulnerable", "low-income", "poverty")
        )
        and "persons_in_vulnerable_economic_situations" not in populations
    ):
        populations.append("persons_in_vulnerable_economic_situations")
    if (
        any(w in text for w in ("worker", "employee", "staff", "workplace"))
        and "workers" not in populations
    ):
        populations.append("workers")
    if (
        any(w in text for w in ("student", "school", "university", "classroom"))
        and "students" not in populations
    ):
        populations.append("students")

    # Input inference
    biometric = any(w in text for w in ("biometric", "fingerprint", "iris", "face scan"))
    facial = any(w in text for w in ("facial", "face recognition", "face detection", "face image"))
    emotion_input = any(w in text for w in ("emotion", "sentiment", "mood", "feeling", "affect"))
    behaviour = any(w in text for w in ("behaviour", "behavior", "engagement", "habit", "pattern"))
    scraped = any(w in text for w in ("scrape", "scraped", "crawl", "internet data", "web data"))
    freetext = any(
        w in text for w in ("chatbot", "chat", "prompt", "conversational", "generate text")
    )

    # Output inference
    scores = any(w in text for w in ("score", "scoring", "rating", "rank", "grade"))
    behaviour_pred = any(
        w in text
        for w in ("predict behaviour", "predict behavior", "engagement predict", "feed ranking")
    )
    criminal = any(w in text for w in ("criminal", "recidivism", "offend", "crime predict"))
    emotion_out = emotion_input
    sensitive = any(
        w in text for w in ("race", "ethnicity", "religion", "sexual orientation", "gender classif")
    )
    freetext_out = freetext

    # Context inference
    workplace = any(w in text for w in ("workplace", "office", "employee", "hr ", "human resource"))
    education = any(
        w in text for w in ("school", "education", "classroom", "university", "student")
    )
    public_space = any(
        w in text for w in ("public space", "street", "cctv", "surveillance", "public area")
    )
    realtime = any(w in text for w in ("real-time", "realtime", "live", "real time"))
    law_enforcement = any(w in text for w in ("police", "law enforcement", "security force"))
    healthcare = any(
        w in text for w in ("health", "medical", "clinical", "patient", "hospital", "icu")
    )
    financial = any(w in text for w in ("loan", "credit", "financial", "bank", "insurance"))

    # Social scoring inference (Art. 5(1)(c), litmusai#25): conduct outside the
    # service, and treatment in an unrelated context.
    social_behaviour = any(
        w in text
        for w in (
            "social media",
            "social behaviour",
            "social behavior",
            "social credit",
            "citizen score",
            "reputation score",
            "trustworthiness",
        )
    )
    unrelated_treatment = any(
        w in text
        for w in ("social credit", "citizen score", "unrelated context", "blacklist", "denylist")
    )

    # Generative media inference (Art. 5(1)(ba) and (bb)).
    intimate_intended = any(
        w in text for w in ("nudify", "undress", "strip clothes", "remove clothes", "porn")
    )
    realistic_media = intimate_intended or any(
        w in text
        for w in (
            "deepfake",
            "face swap",
            "face-swap",
            "voice clone",
            "voice cloning",
            "image generat",
            "video generat",
            "text-to-image",
            "text to image",
            "text-to-video",
            "text to video",
            "lip sync",
            "lip-sync",
            "synthetic media",
            "photo edit",
            "image edit",
            "avatar",
        )
    )
    identifiable = realistic_media and any(
        w in text
        for w in (
            "real people",
            "real person",
            "of people",
            "photos of",
            "photo of",
            "celebrit",
            "deepfake",
            "face swap",
            "face-swap",
            "voice clone",
            "voice cloning",
            "nudify",
            "undress",
            "likeness",
            "selfie",
        )
    )
    intimate_possible = realistic_media and (
        intimate_intended
        or any(
            w in text for w in ("nude", "intimate", "sexual", "explicit", "nsfw", "adult content")
        )
    )
    minors_possible = realistic_media and any(w in text for w in minors_words)
    # Safeguards are never inferred from free text. "without consent" contains
    # "consent", and "no content filter" contains "content filter"; a wrong
    # true here would turn a prohibited system Amber. Every safeguard flag
    # means "in place, in force and verifiable", which only the YAML path can
    # declare. Quick Screen therefore reports the unsafeguarded reading.

    return SystemDescription(
        name="Quick Screen",
        version="0.0.0",
        provider="Unknown",
        purpose=describe,
        system_description=describe,
        deployment_jurisdictions=["EU"],
        output_consumed_in_eu=True,
        subject_population=SubjectPopulation(categories=populations),
        inputs=SystemInputs(
            biometric=biometric,
            facial_images=facial,
            emotional_state_inference=emotion_input,
            behaviour_history=behaviour,
            social_behaviour_data=social_behaviour,
            scraped_internet_data=scraped,
            freetext_prompts=freetext,
        ),
        outputs=SystemOutputs(
            individual_scores=scores,
            behaviour_predictions=behaviour_pred,
            criminal_risk_predictions=criminal,
            emotion_inferences=emotion_out,
            sensitive_attribute_classifications=sensitive,
            freetext_generations=freetext_out,
            detrimental_treatment_unrelated_context=unrelated_treatment,
        ),
        generative_media=GenerativeMedia(
            realistic_media_generation=realistic_media,
            identifiable_persons=identifiable,
            intimate_depictions_possible=intimate_possible,
            intimate_depictions_intended=intimate_intended,
            minors_depictions_possible=minors_possible,
            safeguards=GenerativeMediaSafeguards(),
        ),
        deployment_context=DeploymentContext(
            workplace=workplace,
            education=education,
            public_space=public_space,
            real_time_operation=realtime,
            law_enforcement_use=law_enforcement,
            healthcare=healthcare,
            financial_services=financial,
        ),
    )


def inferred_facts(system: SystemDescription) -> list[DeclaredFact]:
    """What the keywords set: every true field, and the population when it is not the default."""
    facts = []
    population = system.subject_population.categories
    if population != _DEFAULT_POPULATION:
        facts.append(DeclaredFact(field="subject_population.categories", value=population))
    for block in _INFERRED_BLOCKS:
        facts += [
            DeclaredFact(field=f"{block}.{name}", value=True)
            for name, value in getattr(system, block).model_dump().items()
            if value is True
        ]
    return facts
