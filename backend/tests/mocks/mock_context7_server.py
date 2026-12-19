from fastapi import FastAPI, Query

app = FastAPI(title="Local Context7 search mock")


@app.get("/api/v3/search")
def search(
    query: str = Query(min_length=1),
    type: str = Query(default="json"),
) -> dict[str, object]:
    del type
    return {
        "infoSnippets": [
            {
                "libraryId": "/local/context7",
                "content": f"Context7 已检索到问题：{query}",
                "contentTokens": len(query),
                "pageId": "local-doc",
                "breadcrumb": "Local",
                "rank": 1,
            },
        ],
        "codeSnippets": [
            {
                "libraryId": "/local/context7",
                "codeTitle": "Example",
                "codeDescription": "Local E2E example",
                "codeLanguage": "text",
                "codeList": [
                    {
                        "code": "Context7 local search response",
                        "language": "text",
                    },
                ],
                "pageTitle": "Local Context7",
                "rank": 1,
            },
        ],
    }
