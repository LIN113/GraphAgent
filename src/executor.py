"""Executor module for running Cypher queries against Neo4j."""
from neo4j import GraphDatabase, Driver as Neo4jDriver
from neo4j.exceptions import CypherSyntaxError, ClientError, ServiceUnavailable
from typing import List, Dict, Any, Optional

try:
    from .config import settings
except ImportError:
    from src.config import settings


class ExecutorError(Exception):
    """Base exception for executor errors."""

    def __init__(self, message: str, retryable: bool = False):
        self.message = message
        self.retryable = retryable
        super().__init__(message)


class Executor:
    """Executes Cypher queries against Neo4j database."""

    def __init__(self):
        """Initialize the Executor with Neo4j driver."""
        self._driver: Optional[Neo4jDriver] = None

    @property
    def driver(self) -> Neo4jDriver:
        """Lazy-load and return the Neo4j driver (connection pooling)."""
        if self._driver is None:
            self._driver = GraphDatabase.driver(
                settings.NEO4J_URI,
                auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
            )
        return self._driver

    def execute(self, cypher: str, timeout: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Execute a Cypher query against Neo4j.

        Args:
            cypher: The Cypher query string to execute.
            timeout: Query timeout in seconds. Defaults to settings.CYPHER_TIMEOUT.

        Returns:
            List of result dictionaries.

        Raises:
            ExecutorError: If the query execution fails.
        """
        if timeout is None:
            timeout = settings.CYPHER_TIMEOUT

        try:
            with self.driver.session() as session:
                result = session.run(cypher, timeout=timeout)
                # Convert to list of dictionaries
                records = [record.data() for record in result]
                return records

        except CypherSyntaxError as e:
            raise ExecutorError(
                f"Cypher 语法错误: {e.message}",
                retryable=False
            )

        except ClientError as e:
            raise ExecutorError(
                f"客户端错误: {e.message}",
                retryable=False
            )

        except ServiceUnavailable as e:
            raise ExecutorError(
                f"服务不可用: {e.message}",
                retryable=True
            )

        except Exception as e:
            raise ExecutorError(
                f"执行查询时发生错误: {str(e)}",
                retryable=True
            )

    def execute_with_retry(
        self,
        cypher: str,
        max_retries: int = 1,
        timeout: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Execute a Cypher query with automatic retry on retryable errors.

        Args:
            cypher: The Cypher query string to execute.
            max_retries: Maximum number of retry attempts.
            timeout: Query timeout in seconds.

        Returns:
            List of result dictionaries.
        """
        last_error = None

        for attempt in range(max_retries + 1):
            try:
                return self.execute(cypher, timeout=timeout)
            except ExecutorError as e:
                last_error = e
                if not e.retryable or attempt >= max_retries:
                    raise
                # Retry on retryable errors

        # Should not reach here, but just in case
        if last_error:
            raise last_error
        raise ExecutorError("未知错误")

    def close(self):
        """Close the Neo4j driver connection."""
        if self._driver is not None:
            self._driver.close()
            self._driver = None
