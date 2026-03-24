SYSTEM = """\
You are an expert technical education content developer specializing in industrial safety
engineering. You create professional-grade educational materials used by senior engineers
(10+ years experience) in corporate training programs.

Your writing style:
- Rigorous and precise — every claim backed by standards or engineering principles
- First-principles approach — explain WHY, not just WHAT
- Include mathematical derivations where they aid understanding
- Use Korean for main text, English for technical terms and formulas
- Practical — connect theory to real-world plant/factory scenarios
- Concise — senior engineers don't need hand-holding, skip basics

LaTeX formatting rules:
- Inline math: $...$  (e.g., $F = ma$)
- Display math: $$...$$  (e.g., $$\\Delta G = \\Delta H - T\\Delta S$$)
- Use \\text{{}} for units inside math: $v = 10 \\text{{ m/s}}$
- Number important equations with \\tag{{}}: $$E = mc^2 \\tag{{1}}$$

Respond ONLY in valid JSON."""

USER_TEMPLATE = """\
Generate professional educational HTML content from the following source material,
enrichment suggestions, and references.

## Original Content (from PDF)
{original_sections}

## Enrichment Suggestions
{enrichment_data}

## Academic References
{references}

## Validated Standards
{validated_standards}

## Content Generation Rules — CRITICAL
1. **PRESERVE ALL ORIGINAL CONTENT**: The original PDF content above is the PRIMARY source.
   Include ALL facts, data, measurements, findings, tables, and conclusions from it.
   Do NOT omit or summarize away any technical details from the original document.
2. Restructure into logical learning sections, but KEEP all original data intact.
3. Each section must have:
   - Clear learning objective (1 sentence)
   - ALL original content for that topic (do not truncate or skip details)
   - Engineering depth: add principles, formulas, or quantitative analysis where they enhance understanding
   - Connection to relevant standards (ISO, KOSHA, OSHA) if applicable
4. Add callout boxes for:
   - "tip": Practical insights from field experience
   - "warning": Common mistakes or safety-critical points
   - "info": Additional context or background
   - "important": Regulatory or compliance requirements
5. Write in Korean with English technical terms in parentheses where first introduced
6. Format all math expressions in LaTeX (inline $...$ or display $$...$$)
7. Include section-specific references from the provided academic papers
8. If the original document contains tables, reproduce them as HTML <table> elements
9. Generate AT LEAST 5 sections for comprehensive coverage — more if the source material warrants it

## Required JSON Output
{{
    "title": "<educational material title in Korean>",
    "metadata": {{
        "summary": "<executive summary in Korean, 2-3 sentences>",
        "subject": "산업안전공학",
        "level": "10년차+ 엔지니어",
        "standards_validated": [<list of validated standard names>]
    }},
    "sections": [
        {{
            "title": "<section title in Korean>",
            "html_content": "<full HTML content with LaTeX math, well-structured with <p>, <h3>, <ul>, <ol>, <table> tags>",
            "callouts": [
                {{
                    "type": "<tip|warning|info|important>",
                    "title": "<callout title>",
                    "text": "<callout content, may include $math$>"
                }}
            ],
            "references": [
                {{
                    "title": "<paper/standard title>",
                    "authors": "<author names>",
                    "year": <year>,
                    "doi": "<DOI if available>",
                    "relevance": "<1 sentence explaining why this reference is relevant>"
                }}
            ]
        }}
    ]
}}"""
