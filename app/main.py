from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, HTTPException, Response, UploadFile

from app.core.coverage import build_coverage_report
from app.core.exporter import record_revision, testcases_to_tsv, testcases_to_xlsx
from app.core.extractor import extract_requirements_from_text
from app.core.figma_parser import extract_figma_context, figma_context_to_prompt_text
from app.core.gap_reporter import analysis_to_gap_report_markdown
from app.core.parser import parse_file
from app.core.pipeline import PipelineResult, run_pipeline, run_pipeline_from_requirements
from app.core.policy_loader import load_policy_context
from app.core.question_reporter import questions_to_markdown
from app.core.references import build_references
from app.core.requirement_analyzer import analyze_requirements
from app.core.review_reporter import review_to_markdown
from app.core.reviewer import review_testcases
from app.core.sources import load_external_sources
from app.core.test_designer import design_tests
from app.schemas.analysis import ExportGapReportRequest
from app.schemas.design import TestDesignResult
from app.schemas.figma import ExtractFigmaContextResponse, FigmaContext
from app.schemas.requirement import ExtractRequirementsResponse, RequirementExtractionResult
from app.schemas.testcase import (
    ExportTestCasesRequest,
    GenerateTestCasesFromDocumentResponse,
    GenerateTestCasesResponse,
    ReviewTestCasesRequest,
    TestCaseGenerationRequest,
)

load_dotenv()  # .env의 LLM_PROVIDER, API 키, 토큰을 읽는다

app = FastAPI(
    title="QA TC Agent",
    description=(
        "기획서(파일·텍스트·Notion·Asana) + Figma context → 요구사항 추출 → PM/DEV/QA 3관점 분석 → "
        "테스트 설계 → TC 생성 → 커버리지·리뷰 → 회사 TC 양식 엑셀"
    ),
)

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_DIR = BASE_DIR / "data" / "inputs"
INPUT_DIR.mkdir(parents=True, exist_ok=True)

XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


# ──────────────────────────────────────────────────────────────────────
# 공통 입력 (Swagger form)
# ──────────────────────────────────────────────────────────────────────


@dataclass
class SourceInput:
    file: UploadFile | None
    text: str | None
    notion_page_url: str | None
    asana_task_url: str | None
    figma_url: str | None
    figma_context: str | None
    include_figma_images: bool


def source_input(
    file: UploadFile | None = File(default=None, description="기획서 파일(txt, md, pdf, docx, xlsx, xls)"),
    text: str | None = Form(default=None, description="파일 대신 바로 분석할 기획서 텍스트"),
    notion_page_url: str | None = Form(default=None, description="선택: Notion 기획서 페이지 URL (NOTION_TOKEN 필요)"),
    asana_task_url: str | None = Form(default=None, description="선택: Asana 태스크 URL (ASANA_ACCESS_TOKEN 필요)"),
    figma_url: str | None = Form(default=None, description="선택: Figma file/frame URL (FIGMA_ACCESS_TOKEN 필요)"),
    figma_context: str | None = Form(default=None, description="선택: Figma MCP 등에서 추출한 화면/텍스트 컨텍스트"),
    include_figma_images: bool = Form(default=False, description="선택: Figma frame 이미지 URL도 함께 추출"),
) -> SourceInput:
    return SourceInput(file, text, notion_page_url, asana_task_url, figma_url, figma_context, include_figma_images)


def _raise_http(exc: Exception, label: str) -> None:
    if isinstance(exc, HTTPException):
        raise exc
    if isinstance(exc, (ValueError, FileNotFoundError)):
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if isinstance(exc, (NotImplementedError, RuntimeError)):
        raise HTTPException(status_code=501, detail=str(exc)) from exc
    raise HTTPException(status_code=500, detail=f"{label} failed: {exc}") from exc


def _download(content: str | bytes, filename: str, media_type: str) -> Response:
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ──────────────────────────────────────────────────────────────────────
# 상태 / 입력 확인
# ──────────────────────────────────────────────────────────────────────


@app.get("/")
def read_root():
    return {"message": "QA TC Agent is running"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/extract-figma-context", response_model=ExtractFigmaContextResponse, tags=["sources"])
def extract_figma_context_api(
    figma_url: str = Form(..., description="Figma file/frame URL"),
    include_images: bool = Form(default=False),
    max_screens: int = Form(default=30),
):
    try:
        context = extract_figma_context(figma_url, include_images=include_images, max_screens=max_screens)
        return ExtractFigmaContextResponse(message="Figma context extracted successfully", context=context)
    except Exception as exc:
        _raise_http(exc, "Figma context extraction")


@app.post("/fetch-source", tags=["sources"])
def fetch_source(
    notion_page_url: str | None = Form(default=None, description="Notion 페이지 URL"),
    asana_task_url: str | None = Form(default=None, description="Asana 태스크 URL"),
):
    """Notion/Asana에서 가져온 기획서 텍스트를 미리 확인한다."""
    try:
        sources = load_external_sources(notion_page_url=notion_page_url, asana_task_url=asana_task_url)
        if not sources:
            raise ValueError("notion_page_url or asana_task_url is required.")
        return {
            "sources": [
                {"source": name, "text_length": len(text), "text_preview": text[:3000]} for name, text in sources
            ]
        }
    except Exception as exc:
        _raise_http(exc, "Source fetch")


@app.post("/upload", tags=["files"])
async def upload_file(file: UploadFile = File(...)):
    try:
        saved_path = _save_upload(file)
        return {
            "message": "File uploaded successfully",
            "original_filename": file.filename,
            "saved_filename": saved_path.name,
            "saved_path": str(saved_path),
        }
    except Exception as exc:
        _raise_http(exc, "File save")
    finally:
        file.file.close()


@app.post("/parse", tags=["files"])
async def upload_and_parse(file: UploadFile = File(...)):
    try:
        saved_path = _save_upload(file)
        parsed_text = parse_file(saved_path)
        return {
            "message": "File uploaded and parsed successfully",
            "original_filename": file.filename,
            "saved_filename": saved_path.name,
            "text_preview": parsed_text[:3000],
            "text_length": len(parsed_text),
        }
    except Exception as exc:
        _raise_http(exc, "Parse")
    finally:
        file.file.close()


@app.get("/parse-local", tags=["files"])
def parse_local_file(filename: str):
    target_path = _local_input(filename)
    try:
        parsed_text = parse_file(target_path)
        return {"filename": filename, "text_preview": parsed_text[:3000], "text_length": len(parsed_text)}
    except Exception as exc:
        _raise_http(exc, "Parse")


# ──────────────────────────────────────────────────────────────────────
# 단계별 API
# ──────────────────────────────────────────────────────────────────────


@app.post("/extract-requirements", response_model=ExtractRequirementsResponse, tags=["steps"])
async def upload_and_extract_requirements(src: SourceInput = Depends(source_input)):
    try:
        filename, parsed_text = _load_document(src)
        requirements = extract_requirements_from_text(parsed_text)
        return ExtractRequirementsResponse(
            message="Requirements extracted successfully",
            filename=filename,
            text_length=len(parsed_text),
            requirement_count=len(requirements),
            requirements=requirements,
        )
    except Exception as exc:
        _raise_http(exc, "Requirement extraction")
    finally:
        _close(src)


@app.get("/extract-requirements-local", response_model=ExtractRequirementsResponse, tags=["steps"])
def extract_requirements_local(filename: str):
    target_path = _local_input(filename)
    try:
        parsed_text = parse_file(target_path)
        requirements = extract_requirements_from_text(parsed_text)
        return ExtractRequirementsResponse(
            message="Local file parsed and requirements extracted successfully",
            filename=filename,
            text_length=len(parsed_text),
            requirement_count=len(requirements),
            requirements=requirements,
        )
    except Exception as exc:
        _raise_http(exc, "Requirement extraction")


@app.post("/design-tests", response_model=TestDesignResult, tags=["steps"])
def design_tests_api(request: RequirementExtractionResult):
    """요구사항 → 동등분할 / 경계값 / 상태전이 / 결정테이블 설계 표."""
    try:
        policy = load_policy_context(" ".join(r.feature_name + " " + " ".join(r.business_rules) for r in request.requirements))
        analysis = analyze_requirements(request.requirements, policy_context=policy.text)
        return design_tests(request.requirements, analysis=analysis, policy_context=policy.text)
    except Exception as exc:
        _raise_http(exc, "Test design")


@app.post("/generate-testcases", response_model=GenerateTestCasesResponse, tags=["steps"])
def generate_testcases(request: TestCaseGenerationRequest):
    try:
        result = run_pipeline_from_requirements(
            request.requirements,
            perspectives=request.perspectives,
            run_review=request.run_review,
        )
        return GenerateTestCasesResponse(
            message="Testcases generated successfully",
            requirement_count=len(result.requirements),
            testcase_count=len(result.testcases),
            analysis=result.analysis,
            test_design=result.test_design,
            testcases=result.testcases,
            coverage=result.coverage,
            review=result.review,
            policy_files=result.policy_files,
        )
    except Exception as exc:
        _raise_http(exc, "Testcase generation")


@app.post("/review-testcases", tags=["steps"])
def review_testcases_api(request: ReviewTestCasesRequest):
    """이미 있는 TC 초안(직접 쓴 것 포함)을 커버리지 + 리뷰 에이전트로 검토한다."""
    try:
        coverage = build_coverage_report(request.requirements, request.testcases)
        policy = load_policy_context(" ".join(r.feature_name for r in request.requirements))
        review = review_testcases(
            request.requirements,
            request.testcases,
            coverage=coverage,
            policy_context=policy.text,
            use_llm=request.use_llm,
        )
        return {"coverage": coverage, "review": review}
    except Exception as exc:
        _raise_http(exc, "Testcase review")


# ──────────────────────────────────────────────────────────────────────
# 기획서 한 번에 처리 (추출 → 분석 → 설계 → 생성 → 리뷰)
# ──────────────────────────────────────────────────────────────────────


@app.post("/generate-testcases-from-document", response_model=GenerateTestCasesFromDocumentResponse, tags=["pipeline"])
async def generate_testcases_from_document(
    src: SourceInput = Depends(source_input),
    perspectives: str = Form(default="PM,DEV,QA", description="쉼표로 구분한 분석 관점"),
    run_review: bool = Form(default=True, description="생성 후 리뷰 에이전트 실행"),
):
    try:
        filename, parsed_text = _load_document(src)
        figma_api_context = _load_figma_context(src)
        result = run_pipeline(
            parsed_text,
            perspectives=_parse_perspectives(perspectives),
            figma_context=_figma_prompt_text(src, figma_api_context),
            run_review=run_review,
        )
        return GenerateTestCasesFromDocumentResponse(
            message="Requirements extracted and testcases generated successfully",
            filename=filename,
            text_length=len(parsed_text),
            requirement_count=len(result.requirements),
            testcase_count=len(result.testcases),
            analysis=result.analysis,
            figma_context=figma_api_context,
            sources=filename.split(" + "),
            requirements=result.requirements,
            test_design=result.test_design,
            testcases=result.testcases,
            coverage=result.coverage,
            review=result.review,
            policy_files=result.policy_files,
        )
    except Exception as exc:
        _raise_http(exc, "Document testcase generation")
    finally:
        _close(src)


@app.post("/export-testcases-from-document-xlsx", tags=["pipeline"])
async def export_testcases_from_document_xlsx(
    src: SourceInput = Depends(source_input),
    perspectives: str = Form(default="PM,DEV,QA", description="쉼표로 구분한 분석 관점"),
    filename: str = Form(default="testcases", description="확장자를 제외한 다운로드 파일명"),
    sheet: str = Form(default="Web", description="TC를 작성할 템플릿 시트: Web, App, Cms"),
    base_xlsx: UploadFile | None = File(
        default=None,
        description="선택: 이전에 만든 TC 엑셀. 넣으면 해당 시트만 다시 쓰고 History에 'n차 수정'으로 기록",
    ),
    revision_note: str = Form(default="", description="선택: History에 남길 수정 내용 (비우면 자동)"),
):
    try:
        result = _run_from_source(src, perspectives, run_review=False)
        base = await base_xlsx.read() if base_xlsx is not None and base_xlsx.filename else None
        content = testcases_to_xlsx(
            result.testcases,
            sheet=sheet,
            base_xlsx=base,
            revision_note=revision_note,
            references=_references(src),
        )
        return _download(content, _safe_export_filename(filename, "xlsx"), XLSX_MEDIA_TYPE)
    except Exception as exc:
        _raise_http(exc, "Document XLSX export")
    finally:
        _close(src)


@app.post("/export-testcases-from-document-tsv", tags=["pipeline"])
async def export_testcases_from_document_tsv(
    src: SourceInput = Depends(source_input),
    perspectives: str = Form(default="PM,DEV,QA", description="쉼표로 구분한 분석 관점"),
    filename: str = Form(default="testcases", description="확장자를 제외한 다운로드 파일명"),
):
    try:
        result = _run_from_source(src, perspectives, run_review=False)
        return _download(testcases_to_tsv(result.testcases), _safe_export_filename(filename, "tsv"), "text/tab-separated-values; charset=utf-8")
    except Exception as exc:
        _raise_http(exc, "Document TSV export")
    finally:
        _close(src)


@app.post("/export-gap-report-from-document-md", tags=["pipeline"])
async def export_gap_report_from_document_md(
    src: SourceInput = Depends(source_input),
    filename: str = Form(default="gap_report", description="확장자를 제외한 다운로드 파일명"),
):
    try:
        _, parsed_text = _load_document(src)
        requirements = extract_requirements_from_text(parsed_text)
        policy = load_policy_context(parsed_text, _figma_prompt_text(src, _load_figma_context(src)))
        analysis = analyze_requirements(requirements, policy_context=policy.text)
        return _download(analysis_to_gap_report_markdown(analysis), _safe_export_filename(filename, "md"), "text/markdown; charset=utf-8")
    except Exception as exc:
        _raise_http(exc, "Gap report document export")
    finally:
        _close(src)


@app.post("/export-questions-from-document-md", tags=["pipeline"])
async def export_questions_from_document_md(
    src: SourceInput = Depends(source_input),
    perspectives: str = Form(default="PM,DEV,QA", description="쉼표로 구분한 분석 관점"),
    filename: str = Form(default="qa_questions", description="확장자를 제외한 다운로드 파일명"),
):
    """TC 작성 전에: 기획서를 QA 관점으로 검토해 PM·개발에 물어볼 질문 리스트를 만든다.

    블로커(답이 없으면 TC 기대 결과를 정할 수 없는 질문)가 먼저 나온다.
    답을 받으면 확정 내용을 docs/policies/feature에 반영한 뒤 TC를 생성한다.
    """
    try:
        name, parsed_text = _load_document(src)
        requirements = extract_requirements_from_text(parsed_text)
        policy = load_policy_context(parsed_text, _figma_prompt_text(src, _load_figma_context(src)))
        analysis = analyze_requirements(
            requirements, policy_context=policy.text, perspectives=_parse_perspectives(perspectives)
        )
        content = questions_to_markdown(analysis, source=name)
        return _download(content, _safe_export_filename(filename, "md"), "text/markdown; charset=utf-8")
    except Exception as exc:
        _raise_http(exc, "Question export")
    finally:
        _close(src)


@app.post("/export-review-report-from-document-md", tags=["pipeline"])
async def export_review_report_from_document_md(
    src: SourceInput = Depends(source_input),
    perspectives: str = Form(default="PM,DEV,QA", description="쉼표로 구분한 분석 관점"),
    filename: str = Form(default="review_report", description="확장자를 제외한 다운로드 파일명"),
):
    """TC를 생성한 뒤 커버리지 매트릭스와 리뷰 지적사항을 마크다운으로 내려받는다."""
    try:
        result = _run_from_source(src, perspectives, run_review=True)
        content = review_to_markdown(result.coverage, result.review, result.test_design)
        return _download(content, _safe_export_filename(filename, "md"), "text/markdown; charset=utf-8")
    except Exception as exc:
        _raise_http(exc, "Review report export")
    finally:
        _close(src)


# ──────────────────────────────────────────────────────────────────────
# JSON → 파일 변환
# ──────────────────────────────────────────────────────────────────────


@app.post("/export-testcases-tsv", tags=["export"])
def export_testcases_tsv(request: ExportTestCasesRequest):
    try:
        return _download(testcases_to_tsv(request.testcases), _safe_export_filename(request.filename, "tsv"), "text/tab-separated-values; charset=utf-8")
    except Exception as exc:
        _raise_http(exc, "TSV export")


@app.post("/export-testcases-xlsx", tags=["export"])
def export_testcases_xlsx(request: ExportTestCasesRequest):
    try:
        content = testcases_to_xlsx(
            request.testcases, sheet=request.sheet, revision_note=request.revision_note, references=request.references
        )
        return _download(content, _safe_export_filename(request.filename, "xlsx"), XLSX_MEDIA_TYPE)
    except Exception as exc:
        _raise_http(exc, "XLSX export")


@app.post("/record-revision", tags=["export"])
async def record_revision_api(
    file: UploadFile = File(..., description="QA가 직접 수정한 TC 엑셀"),
    description: str = Form(..., description="무엇을 고쳤는지 한 줄 (예: 쿠폰 소진 케이스 2건 추가)"),
    references: str = Form(default="", description="선택: 새로 참고한 파일명·URL (줄바꿈으로 구분)"),
    sheet: str = Form(default="Web", description="참고 자료를 적을 Reference 줄: Web, App, Cms, Pms"),
):
    """엑셀을 직접 고친 뒤 Project_Info > History에 오늘 날짜로 'n차 수정'을 남긴다."""
    try:
        refs = [line.strip() for line in references.splitlines() if line.strip()]
        content = record_revision(await file.read(), description, references=refs, sheet=sheet)
        return _download(content, _safe_export_filename(file.filename or "testcases", "xlsx"), XLSX_MEDIA_TYPE)
    except Exception as exc:
        _raise_http(exc, "Revision record")
    finally:
        file.file.close()


@app.post("/export-gap-report-md", tags=["export"])
def export_gap_report_md(request: ExportGapReportRequest):
    try:
        content = analysis_to_gap_report_markdown(request.analysis, title=request.title)
        return _download(content, _safe_export_filename(request.title, "md"), "text/markdown; charset=utf-8")
    except Exception as exc:
        _raise_http(exc, "Gap report export")


@app.post("/export-review-report-md", tags=["export"])
def export_review_report_md(request: ReviewTestCasesRequest):
    try:
        coverage = build_coverage_report(request.requirements, request.testcases)
        review = review_testcases(request.requirements, request.testcases, coverage=coverage, use_llm=request.use_llm)
        return _download(review_to_markdown(coverage, review), "review_report.md", "text/markdown; charset=utf-8")
    except Exception as exc:
        _raise_http(exc, "Review report export")


# ──────────────────────────────────────────────────────────────────────
# helpers
# ──────────────────────────────────────────────────────────────────────


def _run_from_source(src: SourceInput, perspectives: str, *, run_review: bool) -> PipelineResult:
    _, parsed_text = _load_document(src)
    return run_pipeline(
        parsed_text,
        perspectives=_parse_perspectives(perspectives),
        figma_context=_figma_prompt_text(src, _load_figma_context(src)),
        run_review=run_review,
    )


def _load_document(src: SourceInput) -> tuple[str, str]:
    """파일 / 텍스트 / Notion / Asana 중 들어온 것을 모두 합쳐 하나의 기획서 텍스트로 만든다."""
    names: list[str] = []
    parts: list[str] = []

    if src.text and src.text.strip():
        names.append("inline-text")
        parts.append(src.text.strip())

    if src.file is not None and src.file.filename:
        names.append(src.file.filename)
        parts.append(parse_file(_save_upload(src.file)))

    for name, text in load_external_sources(
        notion_page_url=src.notion_page_url,
        asana_task_url=src.asana_task_url,
    ):
        names.append(name)
        parts.append(f"[SOURCE: {name}]\n{text}")

    if not parts:
        raise ValueError("file, text, notion_page_url, asana_task_url 중 하나는 필요합니다.")

    return " + ".join(names), "\n\n".join(parts)


def _references(src: SourceInput) -> list[str]:
    """엑셀 Project_Info > Reference에 남길 참고 자료 (파일명, Notion/Asana/Figma URL, Figma context)."""
    return build_references(
        file_names=[src.file.filename] if src.file is not None and src.file.filename else [],
        text_input=bool(src.text and src.text.strip()),
        notion_page_url=src.notion_page_url,
        asana_task_url=src.asana_task_url,
        figma_url=src.figma_url,
        figma_context=bool(src.figma_context and src.figma_context.strip()),
    )


def _save_upload(file: UploadFile) -> Path:
    if not file.filename:
        raise ValueError("Filename is missing.")
    saved_path = INPUT_DIR / f"{uuid4().hex}{Path(file.filename).suffix.lower()}"
    with saved_path.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return saved_path


def _local_input(filename: str) -> Path:
    target_path = (INPUT_DIR / filename).resolve()
    if INPUT_DIR.resolve() not in target_path.parents or not target_path.exists():
        raise HTTPException(status_code=404, detail="File not found.")
    return target_path


def _load_figma_context(src: SourceInput) -> FigmaContext | None:
    if not src.figma_url or not src.figma_url.strip():
        return None
    return extract_figma_context(src.figma_url.strip(), include_images=src.include_figma_images)


def _figma_prompt_text(src: SourceInput, figma_context: FigmaContext | None) -> str:
    parts: list[str] = []
    if src.figma_context and src.figma_context.strip():
        parts.append(src.figma_context.strip())
    if figma_context:
        parts.append(figma_context_to_prompt_text(figma_context))
    return "\n\n".join(parts)


def _close(src: SourceInput) -> None:
    if src.file is not None:
        src.file.file.close()


def _parse_perspectives(perspectives: str) -> list[str]:
    parsed = [p.strip().upper() for p in perspectives.split(",") if p.strip()]
    if not parsed:
        raise ValueError("At least one perspective is required.")
    return parsed


def _safe_export_filename(filename: str, extension: str) -> str:
    stem = Path(filename).stem or "testcases"
    safe_stem = "".join(char if char.isalnum() or char in {"-", "_"} else "_" for char in stem).strip("_")
    return f"{safe_stem or 'testcases'}.{extension}"
