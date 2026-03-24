from typing import TypedDict


class Section(TypedDict, total=False):
    title: str
    html_content: str
    images: list[dict]
    diagrams: list[dict]
    callouts: list[dict]
    references: list[dict]


class PipelineState(TypedDict, total=False):
    # Input
    pdf_path: str
    job_id: str

    # Preprocessing output
    raw_markdown: str
    sections: list[Section]
    images: list[dict]
    metadata: dict

    # Validation
    validation_score: float
    validation_issues: list[str]
    validation_iteration: int

    # Enrichment
    references: list[dict]
    supplementary_content: list[dict]

    # Generation
    educational_sections: list[Section]

    # Output
    html_output: str
    output_path: str
    error: str
