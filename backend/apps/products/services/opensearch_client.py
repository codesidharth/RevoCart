
import os

from opensearchpy import OpenSearch


def get_opensearch_client():
    host = os.getenv("OPENSEARCH_HOST", "opensearch")
    port = int(os.getenv("OPENSEARCH_PORT", "9200"))

    client = OpenSearch(
        hosts=[
            {
                "host": host,
                "port": port,
            }
        ],
        use_ssl=False,
        verify_certs=False,
        timeout=10,
    )

    return client
