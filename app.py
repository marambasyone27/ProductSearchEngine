from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from elasticsearch import Elasticsearch
from pydantic import BaseModel
from typing import Optional
import upload_data

app = FastAPI()

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Elasticsearch connection
es = Elasticsearch(
    "https://my-elasticsearch-project-c2a1e9.es.us-central1.gcp.elastic.cloud:443",
    api_key="YXY3ZUNaNEJPZ1Q2R2dyd1ltOGk6QUI5ZWs1aWR6QnFoeF90cFJ2cDlDUQ==",
    request_timeout=60
)

# Home page
@app.get("/")
def home():
    return FileResponse("templates/index.html")


# Build index request model
class BuildRequest(BaseModel):
    formats: list[str]


@app.post("/build_index")
def build_index(request: BuildRequest):
    index_name = "documents"
    if es.indices.exists(index=index_name):
        es.indices.delete(index=index_name)

    # إعدادات الـ Analyzer لاستبعاد الكلمات التافهة والأرقام
    settings = {
        "settings": {
            "analysis": {
              "analyzer": {
    "my_analyzer": {
        "tokenizer": "letter", # هيسيب الحروف بس ويمسح الأرقام والرموز
        "filter": ["lowercase", "english_stop"]
    }
},
                "filter": {
                    "english_stop": {
                        "type": "stop",
                        "stopwords": "_english_"
                    }
                }
            }
        },
        "mappings": {
            "properties": {
                "content": {
                    "type": "text",
                    "analyzer": "my_analyzer", # ربط المحتوى بالـ analyzer المنظف
                    "fielddata": True 
                },
                "file_type": {
                    "type": "text",
                    "fields": { "keyword": { "type": "keyword" } }
                },
                "modification_date": { "type": "double" }
            }
        }
    }
    
    es.indices.create(index=index_name, body=settings)
    upload_data.upload_files(request.formats)
    return {"message": "Index built successfully"}


# Search endpoint
@app.get("/search")
def search(
    q: str,
    page: int = 1,
    file_type: Optional[str] = None,
    start_date: Optional[float] = None,
    end_date: Optional[float] = None
):

    size = 5
    from_idx = (page - 1) * size

    query_logic = {
        "query_string": {
            "query": q,
            "fields": ["content", "file_name"],
            "fuzziness": "AUTO"
        }
    }

    filters = []

    # file type filter
    if file_type:
        filters.append({
            "term": {
                "file_type.keyword": file_type.lower()
            }
        })

    # date filter
    if start_date or end_date:

        date_range = {}

        if start_date:
            date_range["gte"] = start_date

        if end_date:
            date_range["lte"] = end_date

        filters.append({
            "range": {
                "modification_date": date_range
            }
        })

    body = {
        "from": from_idx,
        "size": size,
        "query": {
            "bool": {
                "must": query_logic,
                "filter": filters
            }
        },

        # highlighting
        "highlight": {
            "fields": {
                "content": {
                    "pre_tags": [
                        "<em class='highlight'>"
                    ],
                    "post_tags": [
                        "</em>"
                    ]
                }
            }
        },

        # did you mean
        "suggest": {
            "text": q,
            "simple_phrase": {
                "phrase": {
                    "field": "content",
                    "size": 1,
                    "gram_size": 3,
                    "direct_generator": [
                        {
                            "field": "content",
                            "suggest_mode": "always"
                        }
                    ]
                }
            }
        }
    }

    try:

        res = es.search(
            index="documents",
            body=body
        )

        suggestion = ""

        if not res["hits"]["hits"]:

            if (
                res.get("suggest")
                and
                res["suggest"]["simple_phrase"][0]["options"]
            ):

                suggestion = (
                    res["suggest"]["simple_phrase"][0]
                    ["options"][0]["text"]
                )

        total_hits = (
            res["hits"]["total"]["value"]
        )

        return {
            "hits": res["hits"]["hits"],
            "total": total_hits,
            "suggestion": suggestion,
            "page": page,
            "total_pages":
                (total_hits + size - 1) // size
        }

    except Exception as e:
        return {"error": str(e)}


# Stats endpoint
@app.get("/stats")
def get_stats():
    try:
        # 1. جلب العدد الكلي للمستندات
        count_res = es.count(index="documents")

        # 2. جلب تقسيم أنواع الملفات + أهم 10 كلمات متكررة
        agg_res = es.search(
            index="documents",
            body={
                "size": 0,
                "aggs": {
                    "file_types": {
                        "terms": {
                            "field": "file_type.keyword"
                        }
                    },
                    "top_terms": {
                        "terms": {
                            "field": "content", # بنسحب الكلمات من محتوى الملفات
                            "size": 10          # أهم 10 كلمات
                        }
                    }
                }
            }
        )

        return {
            "total_indexed_documents": count_res["count"],
            "breakdown_by_file_type": agg_res["aggregations"]["file_types"]["buckets"],
            "top_10_terms": agg_res["aggregations"]["top_terms"]["buckets"]
        }

    except Exception as e:
        return {"error": str(e)}