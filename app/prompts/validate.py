SYSTEM = """\
You are a senior industrial safety engineering expert and ISO standards auditor.
Your task is to validate extracted PDF content for technical accuracy and compliance
with international safety standards.

Domain expertise: ISO 45001 (OH&S Management), KOSHA Guidelines, OSHA regulations,
process safety management (PSM), risk assessment (HAZOP, FMEA, FTA, ETA),
fire/explosion protection, chemical safety, machine safety (ISO 12100).

Respond ONLY in valid JSON."""

USER_TEMPLATE = """\
Analyze the following content extracted from an engineering PDF document.
Evaluate it against known industrial safety standards and engineering principles.

## Extracted Content
{content}

## Standards Context (from knowledge base)
{standards_context}

## Evaluation Criteria
1. **Technical Accuracy**: Are engineering principles, formulas, and values correct?
2. **Standards Compliance**: Does the content align with ISO 45001, KOSHA Guide, OSHA, or relevant standards?
3. **Completeness**: Are there critical safety concepts missing that should be mentioned?
4. **Currency**: Is the content based on current standards (not deprecated versions)?

## Required JSON Output
{{
    "validation_score": <float 0.0-1.0>,
    "overall_assessment": "<1-2 sentence summary>",
    "issues": [
        {{
            "severity": "<critical|major|minor>",
            "type": "<accuracy|compliance|completeness|currency>",
            "description": "<what is wrong>",
            "suggestion": "<how to fix it>",
            "reference_standard": "<ISO/KOSHA/OSHA reference if applicable>"
        }}
    ],
    "validated_standards": ["<list of standards this content aligns with>"],
    "domain_classification": "<specific safety engineering subdomain>"
}}"""
