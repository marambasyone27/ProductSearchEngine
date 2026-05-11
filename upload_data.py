import os
import json
import pandas as pd

from PyPDF2 import PdfReader

from elasticsearch import (
    Elasticsearch,
    helpers
)


es = Elasticsearch(
    "https://my-elasticsearch-project-c2a1e9.es.us-central1.gcp.elastic.cloud:443",
    api_key="YXY3ZUNaNEJPZ1Q2R2dyd1ltOGk6QUI5ZWs1aWR6QnFoeF90cFJ2cDlDUQ=="
)
DATA_FOLDER = "data/"



def extract_text(file_path):

    ext = (
        os.path.splitext(file_path)[1]
        .lower()
    )

    content = ""

    try:

      
        if ext == ".txt":

            with open(
                file_path,
                "r",
                encoding="utf-8"
            ) as f:

                content = f.read()

        elif ext == ".pdf":

            reader = PdfReader(file_path)

            for page in reader.pages:

                text = page.extract_text()

                if text:
                    content += text

        elif ext == ".csv":

            df = pd.read_csv(file_path)

            content = df.to_string()

        elif ext == ".xlsx":

            df = pd.read_excel(file_path)

            content = df.to_string()

        elif ext == ".json":

            with open(
                file_path,
                "r",
                encoding="utf-8"
            ) as f:

                content = json.dumps(
                    json.load(f)
                )

    except Exception as e:

        print(
            f"Error reading {file_path}: {e}"
        )

    return content


def upload_files(selected_formats):

    if not os.path.exists(DATA_FOLDER):

        print(
            f"Folder '{DATA_FOLDER}' not found"
        )

        return

    actions = []

    for filename in os.listdir(DATA_FOLDER):

        file_path = os.path.join(
            DATA_FOLDER,
            filename
        )

        if os.path.isfile(file_path):

            ext = (
                os.path.splitext(filename)[1]
                .lower()
                .replace(".", "")
            )

            if ext not in [
                f.replace(".", "")
                for f in selected_formats
            ]:
                continue

            text = extract_text(file_path)

            mod_time = os.path.getmtime(
                file_path
            )

            doc = {

                "_index": "documents",

                "_source": {

                    "file_name": filename,

                    "file_type": ext,

                    "content": text,

                    "modification_date":
                        mod_time
                }
            }

            actions.append(doc)

    by_type = {}
    for a in actions:
        t = a["_source"]["file_type"]
        by_type[t] = by_type.get(t, 0) + 1

    if actions:

        helpers.bulk(es, actions)

        print(
            f"Uploaded {len(actions)} files"
        )

    else:

        print("No files found")

    return {"total": len(actions), "by_type": by_type}


if __name__ == "__main__":

    upload_files([
        ".pdf",
        ".txt",
        ".csv",
        ".xlsx",
        ".json"
    ])