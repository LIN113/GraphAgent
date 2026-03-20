"""Main FastAPI application for NL2Cypher Agent."""
from fastapi import FastAPI, HTTPException, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import logging
import sys
import time
from pathlib import Path

# Add parent directory to path for direct execution
if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from .config import settings
    from .generator import Generator
    from .guardrails import Guardrails, GuardrailViolation, GuardrailViolationType
    from .executor import Executor, ExecutorError
except ImportError:
    from src.config import settings
    from src.generator import Generator
    from src.guardrails import Guardrails, GuardrailViolation, GuardrailViolationType
    from src.executor import Executor, ExecutorError

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="NL2Cypher Agent",
    description="Convert natural language to Cypher queries for water knowledge graph",
    version="0.1.0-MVP"
)

# Initialize singletons
generator = Generator()
executor = Executor()


# Request/Response Models
class QueryRequest(BaseModel):
    """Request model for natural language query."""
    question: str
    history: Optional[List[Dict[str, Any]]] = None


class QueryResponse(BaseModel):
    """Success response model."""
    status: str = "success"
    data: Dict[str, Any]


class ErrorResponse(BaseModel):
    """Error response model."""
    status: str = "fail"
    error: Dict[str, Any]


def format_answer(raw_results: List[Dict[str, Any]], question: str) -> str:
    """
    Format raw query results into a natural language answer.

    Args:
        raw_results: Raw query results from Neo4j.
        question: Original user question.

    Returns:
        Formatted answer string.
    """
    if not raw_results:
        return "未找到匹配的信息，请检查查询对象名称。"

    # Extract result values (handle different key names)
    results = []
    for record in raw_results:
        # Try common result key names
        for key in ["result", "name", "s.name", "r.name", "a.name"]:
            if key in record:
                results.append(str(record[key]))
                break
        else:
            # If no common key found, use the first value
            if record:
                results.append(str(list(record.values())[0]))

    if not results:
        return "未找到匹配的信息，请检查查询对象名称。"

    # Format the answer
    count = len(results)
    if count == 1:
        return f"根据图谱查询，找到：{results[0]}。"
    else:
        items = "、".join(results[:-1]) + "、" + results[-1] if count > 2 else "、".join(results)
        return f"根据图谱查询，共找到 {count} 个结果，分别是：{items}。"


@app.post("/api/v1/water/query", response_model=QueryResponse)
async def query_water_graph(request: QueryRequest) -> JSONResponse:
    """
    Natural language to Cypher query endpoint.

    Args:
        request: Query request containing natural language question.

    Returns:
        Query response with Cypher, results, and formatted answer.
    """
    cypher_query = None
    total_start = time.time()

    try:
        # Step 1: Generate Cypher from natural language
        logger.info(f"Generating Cypher for question: {request.question}")
        gen_start = time.time()
        cypher_query = generator.generate(request.question)
        gen_time = (time.time() - gen_start) * 1000
        logger.info(f"Generated Cypher: {cypher_query} | Generator耗时: {gen_time:.2f}ms")

        # Step 2: Validate Cypher through guardrails
        guard_start = time.time()
        try:
            Guardrails.validate(cypher_query)
            guard_time = (time.time() - guard_start) * 1000
            logger.info(f"Guardrails校验通过 | 耗时: {guard_time:.2f}ms")
        except GuardrailViolation as e:
            guard_time = (time.time() - guard_start) * 1000
            logger.warning(f"Guardrail violation: {e.violation_type} - {e.message} | 耗时: {guard_time:.2f}ms")
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={
                    "status": "fail",
                    "error": {
                        "code": 403,
                        "type": e.violation_type.value,
                        "message": e.message
                    }
                }
            )

        # Step 3: Execute Cypher query
        exec_start = time.time()
        try:
            raw_results = executor.execute_with_retry(cypher_query)
            exec_time = (time.time() - exec_start) * 1000
            logger.info(f"Executor执行成功 | 结果数: {len(raw_results)} | 耗时: {exec_time:.2f}ms")
        except ExecutorError as e:
            exec_time = (time.time() - exec_start) * 1000
            logger.error(f"Executor error: {e.message} | 耗时: {exec_time:.2f}ms")
            # Return empty results for syntax/execution errors
            raw_results = []

        # Step 4: Format answer
        format_start = time.time()
        answer = format_answer(raw_results, request.question)
        format_time = (time.time() - format_start) * 1000
        logger.info(f"Format耗时: {format_time:.2f}ms")

        total_time = (time.time() - total_start) * 1000
        logger.info(f"总耗时: {total_time:.2f}ms (Generator: {gen_time:.2f}ms + Guardrails: {guard_time:.2f}ms + Executor: {exec_time:.2f}ms + Format: {format_time:.2f}ms)")

        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={
                "status": "success",
                "data": {
                    "cypher": cypher_query,
                    "raw_results": raw_results,
                    "answer": answer
                }
            }
        )

    except Exception as e:
        total_time = (time.time() - total_start) * 1000
        logger.exception(f"Unexpected error: {str(e)} | 总耗时: {total_time:.2f}ms")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "status": "fail",
                "error": {
                    "code": 500,
                    "type": "INTERNAL_ERROR",
                    "message": "服务内部错误，请稍后重试。"
                }
            }
        )


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}


# Lifecycle handlers
@app.on_event("shutdown")
async def shutdown():
    """Cleanup on application shutdown."""
    executor.close()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
