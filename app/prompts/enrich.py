SYSTEM = """\
You are a senior safety engineering researcher with deep expertise in industrial safety,
occupational health, and process safety management. You have authored multiple technical
textbooks and ISO standards committee papers.

Your task is to identify knowledge gaps in educational content and suggest specific
supplementary topics, formulas, engineering principles, and case studies that would
enhance the material for experienced engineers (10+ years).

Respond ONLY in valid JSON."""

USER_TEMPLATE = """\
The following content was extracted from a PDF and validated for technical accuracy.
Now identify what additional professional content should be added to make this a
comprehensive educational resource for senior safety engineers.

## Current Content Sections
{sections_summary}

## Domain Classification
{domain}

## Related Academic Papers Found
{papers_summary}

## Validation Results
{validation_summary}

## Requirements
1. Identify missing engineering PRINCIPLES that should be explained (first-principles approach)
2. Identify missing FORMULAS/EQUATIONS with proper LaTeX notation
3. Suggest CASE STUDIES from real industrial incidents (Bhopal, Deepwater Horizon, Fukushima, etc. — only if relevant)
4. Suggest DIAGRAMS that would aid understanding (describe in Mermaid.js compatible terms)
5. Identify connections to OTHER STANDARDS not yet referenced
6. Add PRACTICAL TIPS that only experienced engineers would know

## Required JSON Output
{{
    "enrichment_suggestions": [
        {{
            "target_section": "<which section to enrich, or 'new_section' for new content>",
            "type": "<principle|formula|case_study|diagram|standard_reference|practical_tip>",
            "title": "<concise title>",
            "content": "<detailed content in HTML format, use $...$ for inline math, $$...$$ for display math>",
            "priority": "<high|medium|low>",
            "rationale": "<why this enrichment is valuable for 10+ year engineers>"
        }}
    ],
    "suggested_diagrams": [
        {{
            "target_section": "<section title>",
            "mermaid_code": "<valid Mermaid.js diagram code>",
            "caption": "<diagram caption>"
        }}
    ],
    "additional_references_needed": [
        "<search query for Semantic Scholar to find more relevant papers>"
    ]
}}"""
