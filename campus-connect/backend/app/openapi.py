"""OpenAPI document generated from the route registry and the Pydantic models."""
import re

from .http import ROUTES
from .resources import RESOURCES


def spec():
    paths, schemas = {}, {}

    def add(model):
        schema = model.model_json_schema(ref_template="#/components/schemas/{model}")
        schemas.update(schema.pop("$defs", {}))
        schemas[model.__name__] = schema
        return {"required": True, "content": {"application/json": {"schema": {"$ref": f"#/components/schemas/{model.__name__}"}}}}

    for r in ROUTES:
        path = re.sub(r":int}", "}", r["path"])
        op = {"summary": (r["fn"].__doc__ or r["fn"].__name__.replace("_", " ")).strip(),
              "tags": [path.split("/")[2]], "responses": {"200": {"description": "OK"}},
              "parameters": [{"name": n, "in": "path", "required": True, "schema": {"type": "string"}} for n in re.findall(r"{(\w+)}", path)]}
        if not r["public"]:
            op["security"] = [{"bearer": []}]
        if r["roles"]:
            op["description"] = "Roles: " + ", ".join(r["roles"])
        if r["body"]:
            op["requestBody"] = add(r["body"])
        paths.setdefault(path, {})[r["method"].lower()] = op
    for key, res in RESOURCES.items():
        if key == "timetable":
            continue
        paths[f"/api/faculty/{key}"] = {
            "get": {"summary": f"List {res['title']} (paginated: page, page_size, q)", "tags": ["faculty"], "security": [{"bearer": []}], "responses": {"200": {"description": "OK"}}},
            "post": {"summary": f"Create in {res['title']} (permission: {res['perm']})", "tags": ["faculty"], "security": [{"bearer": []}],
                     "requestBody": add(res["model"]), "responses": {"200": {"description": "OK"}}}}
    return {"openapi": "3.1.0", "info": {"title": "Campus Connect API", "version": "1.0.0"}, "paths": paths,
            "components": {"schemas": schemas, "securitySchemes": {"bearer": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}}}}
