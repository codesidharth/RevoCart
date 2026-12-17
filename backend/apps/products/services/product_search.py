
import logging
from decimal import Decimal, InvalidOperation

from apps.products.models import Product
from apps.products.services.opensearch_client import get_opensearch_client


logger = logging.getLogger(__name__)

INDEX_NAME = "revocart_products"


INDEX_MAPPING = {
    "settings": {
        "index": {
            "number_of_shards": 1,
            "number_of_replicas": 0,
        }
    },
    "mappings": {
        "properties": {
            "id": {"type": "keyword"},
            "sku": {"type": "keyword"},
            "name": {
                "type": "text",
                "fields": {
                    "keyword": {"type": "keyword"}
                },
            },
            "description": {"type": "text"},
            "brand": {"type": "text"},
            "category": {"type": "text"},
            "model_number": {"type": "keyword"},
            "condition": {"type": "keyword"},
            "grade": {"type": "keyword"},
            "price": {"type": "double"},
            "stock_quantity": {"type": "integer"},
            "status": {"type": "keyword"},
            "ram_gb": {"type": "integer"},
            "storage_gb": {"type": "integer"},
            "created_at": {"type": "date"},
        }
    },
}


def create_product_index():
    client = get_opensearch_client()

    if not client.indices.exists(index=INDEX_NAME):
        client.indices.create(
            index=INDEX_NAME,
            body=INDEX_MAPPING,
        )

    return client.indices.exists(index=INDEX_NAME)


def index_product(product):
    client = get_opensearch_client()

    if not client.indices.exists(index=INDEX_NAME):
        create_product_index()

    specification = getattr(product, "specifications", None)

    document = {
        "id": str(product.id),
        "sku": product.sku,
        "name": product.name,
        "description": product.description,
        "brand": product.brand.name,
        "category": product.category.name,
        "model_number": product.model_number,
        "condition": product.condition,
        "grade": product.grade,
        "price": float(product.price),
        "stock_quantity": product.stock_quantity,
        "status": product.status,
        "ram_gb": specification.ram_gb if specification else None,
        "storage_gb": specification.storage_gb if specification else None,
        "created_at": product.created_at.isoformat(),
    }

    client.index(
        index=INDEX_NAME,
        id=str(product.id),
        body=document,
        refresh=True,
    )

    return document


def delete_product_from_index(product_id):
    client = get_opensearch_client()

    if client.indices.exists(index=INDEX_NAME):
        if client.exists(index=INDEX_NAME, id=str(product_id)):
            client.delete(
                index=INDEX_NAME,
                id=str(product_id),
                refresh=True,
            )


def search_products(query, params):
    """
    Search products using OpenSearch with pagination.

    Returns a dictionary containing product IDs and total count.
    Returns None when OpenSearch is unavailable.
    """

    filters = []

    condition = params.get("condition")
    grade = params.get("grade")
    brand = params.get("brand")
    category = params.get("category")

    if condition:
        filters.append({"term": {"condition": condition.upper()}})

    if grade:
        filters.append({"term": {"grade": grade.upper()}})

    if brand:
        filters.append({
            "match": {
                "brand": {
                    "query": brand,
                    "operator": "and"
                }
            }
        })

    if category:
        filters.append({
            "match": {
                "category": {
                    "query": category,
                    "operator": "and"
                }
            }
        })

    try:
        min_price = params.get("min_price")
        max_price = params.get("max_price")

        price_range = {}

        if min_price:
            price_range["gte"] = float(Decimal(min_price))

        if max_price:
            price_range["lte"] = float(Decimal(max_price))

        if price_range:
            filters.append({"range": {"price": price_range}})

        ram_gb = params.get("ram_gb")
        storage_gb = params.get("storage_gb")

        if ram_gb:
            filters.append({"term": {"ram_gb": int(ram_gb)}})

        if storage_gb:
            filters.append({"term": {"storage_gb": int(storage_gb)}})

    except (ValueError, InvalidOperation):
        raise ValueError("Invalid price, RAM or storage filter.")

    search_query = {
        "bool": {
            "must": (
                [{
                    "multi_match": {
                        "query": query,
                        "fields": [
                            "name^3",
                            "brand^2",
                            "category^2",
                            "description",
                            "sku",
                            "model_number",
                        ],
                        "fuzziness": "AUTO",
                    }
                }]
                if query else [{"match_all": {}}]
            ),
            "filter": filters,
        }
    }

    try:
        page = int(params.get("page", 1))
        page_size = int(params.get("page_size", 12))

        if page < 1 or page_size < 1 or page_size > 100:
            raise ValueError

        start = (page - 1) * page_size

        client = get_opensearch_client()

        response = client.search(
            index=INDEX_NAME,
            body={
                "query": search_query,
                "from": start,
                "size": page_size,
                "track_total_hits": True,
            },
        )

        hits = response["hits"]["hits"]

        return {
            "ids": [hit["_id"] for hit in hits],
            "total": response["hits"]["total"]["value"],
            "page": page,
            "page_size": page_size,
        }

    except ValueError:
        raise ValueError("Invalid page or page_size value.")

    except Exception:
        logger.exception(
            "OpenSearch unavailable. PostgreSQL fallback will be used."
        )
        return None
