"""Export OpenAPI spec and optionally convert to Postman collection.

Usage:
    # Export OpenAPI JSON only
    python scripts/api/export_openapi.py

    # Export OpenAPI + Postman collection
    python scripts/api/export_openapi.py --postman

    # Custom output directory
    python scripts/api/export_openapi.py --postman --output-dir docs/api
"""

import argparse
import json
import sys
from pathlib import Path


def get_openapi_spec() -> dict:
    """Generate the OpenAPI spec from the FastAPI app (no server needed)."""
    from src.api.app import create_app

    app = create_app()
    return app.openapi()


def openapi_to_postman(spec: dict) -> dict:
    """Convert an OpenAPI 3.x spec to a Postman Collection v2.1 format."""
    collection: dict = {
        "info": {
            "name": spec.get("info", {}).get("title", "API Collection"),
            "description": spec.get("info", {}).get("description", ""),
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "variable": [
            {"key": "baseUrl", "value": "http://localhost:8080", "type": "string"},
        ],
        "item": [],
    }

    # Group by tags
    tag_folders: dict[str, list] = {}

    for path, methods in spec.get("paths", {}).items():
        for method, operation in methods.items():
            if method in ("parameters", "servers", "summary", "description"):
                continue

            tags = operation.get("tags", ["default"])
            tag = tags[0] if tags else "default"

            # Build URL parts
            url_path = path.lstrip("/")
            # Convert {param} to :param for Postman
            postman_path = url_path.replace("{", ":").replace("}", "")
            path_segments = postman_path.split("/")

            # Build query params from parameters
            query_params = []
            path_vars = []
            for param in operation.get("parameters", []):
                if param.get("in") == "query":
                    query_params.append(
                        {
                            "key": param["name"],
                            "value": "",
                            "description": param.get("description", ""),
                            "disabled": not param.get("required", False),
                        }
                    )
                elif param.get("in") == "path":
                    path_vars.append(
                        {
                            "key": param["name"],
                            "value": "",
                            "description": param.get("description", ""),
                        }
                    )

            # Build request body
            body = None
            request_body = operation.get("requestBody", {})
            if request_body:
                content = request_body.get("content", {})
                json_content = content.get("application/json", {})
                schema = json_content.get("schema", {})

                # Resolve $ref if present
                example = _schema_to_example(schema, spec)
                body = {
                    "mode": "raw",
                    "raw": json.dumps(example, indent=2),
                    "options": {"raw": {"language": "json"}},
                }

            item = {
                "name": operation.get("summary", f"{method.upper()} {path}"),
                "request": {
                    "method": method.upper(),
                    "header": [],
                    "url": {
                        "raw": f"{{{{baseUrl}}}}/{url_path}",
                        "host": ["{{baseUrl}}"],
                        "path": path_segments,
                    },
                    "description": operation.get("description", ""),
                },
            }

            if query_params:
                item["request"]["url"]["query"] = query_params
            if path_vars:
                item["request"]["url"]["variable"] = path_vars
            if body:
                item["request"]["body"] = body
                item["request"]["header"].append(
                    {
                        "key": "Content-Type",
                        "value": "application/json",
                    }
                )

            # Add expected responses as examples
            responses = []
            for status_code, resp_def in operation.get("responses", {}).items():
                responses.append(
                    {
                        "name": f"{status_code} {resp_def.get('description', '')}",
                        "status": resp_def.get("description", ""),
                        "code": int(status_code) if status_code.isdigit() else 200,
                        "_postman_previewlanguage": "json",
                        "header": [],
                        "body": "",
                    }
                )
            if responses:
                item["response"] = responses

            if tag not in tag_folders:
                tag_folders[tag] = []
            tag_folders[tag].append(item)

    # Build folder structure
    for tag_name, items in tag_folders.items():
        collection["item"].append(
            {
                "name": tag_name.title(),
                "item": items,
            }
        )

    return collection


def _schema_to_example(schema: dict, spec: dict) -> dict | list | str:
    """Generate an example value from an OpenAPI schema."""
    if "$ref" in schema:
        ref_path = schema["$ref"].replace("#/", "").split("/")
        resolved = spec
        for part in ref_path:
            resolved = resolved.get(part, {})
        schema = resolved

    if "example" in schema:
        return schema["example"]

    schema_type = schema.get("type", "object")

    if schema_type == "object":
        result = {}
        for prop_name, prop_schema in schema.get("properties", {}).items():
            result[prop_name] = _schema_to_example(prop_schema, spec)
        return result
    elif schema_type == "array":
        items = schema.get("items", {})
        return [_schema_to_example(items, spec)]
    elif schema_type == "string":
        if "enum" in schema:
            return schema["enum"][0]
        if "format" in schema:
            formats = {"date-time": "2026-03-10T10:00:00Z", "uuid": "550e8400-e29b-41d4-a716-446655440000"}
            return formats.get(schema["format"], "string")
        return schema.get("default", "string")
    elif schema_type == "integer":
        return schema.get("default", 0)
    elif schema_type == "number":
        return schema.get("default", 0.0)
    elif schema_type == "boolean":
        return schema.get("default", False)

    # anyOf / oneOf — take the first option
    for key in ("anyOf", "oneOf"):
        if key in schema and schema[key]:
            return _schema_to_example(schema[key][0], spec)

    return {}


def main() -> None:
    """Export OpenAPI spec and optionally a Postman collection."""
    parser = argparse.ArgumentParser(description="Export OpenAPI spec and Postman collection")
    parser.add_argument("--postman", action="store_true", help="Also generate Postman collection")
    parser.add_argument("--output-dir", default="docs/api", help="Output directory (default: docs/api)")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print("Generating OpenAPI spec from FastAPI app...")
    spec = get_openapi_spec()

    # Write OpenAPI spec
    openapi_path = output_dir / "openapi.json"
    openapi_path.write_text(json.dumps(spec, indent=2))
    print(f"  OpenAPI spec: {openapi_path}")

    # Also write YAML if pyyaml is available
    try:
        import yaml

        yaml_path = output_dir / "openapi.yaml"
        yaml_path.write_text(yaml.dump(spec, default_flow_style=False, sort_keys=False, allow_unicode=True))
        print(f"  OpenAPI YAML: {yaml_path}")
    except ImportError:
        pass

    if args.postman:
        print("Converting to Postman collection...")
        postman = openapi_to_postman(spec)
        postman_path = output_dir / "postman_collection.json"
        postman_path.write_text(json.dumps(postman, indent=2))
        print(f"  Postman collection: {postman_path}")
        print(f"\nImport into Postman: File > Import > Upload Files > {postman_path}")

    # Summary
    paths = spec.get("paths", {})
    endpoint_count = sum(
        len([m for m in methods if m not in ("parameters", "servers", "summary", "description")])
        for methods in paths.values()
    )
    print(f"\n{endpoint_count} endpoints across {len(paths)} paths")
    print("\nSwagger UI:  http://localhost:8080/docs")
    print("ReDoc:       http://localhost:8080/redoc")
    print("OpenAPI JSON: http://localhost:8080/openapi.json")


if __name__ == "__main__":
    main()
