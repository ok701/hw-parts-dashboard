"""Local ST dashboard server with Gemini datasheet extraction.

Run:
    python3 server.py

Then open:
    http://localhost:8765/dashboard.html
"""

from __future__ import annotations

import json
import mimetypes
import os
import re
import tempfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

try:
    from dotenv import load_dotenv
except Exception:
    load_dotenv = None


ROOT = Path(__file__).resolve().parent
HOST = "localhost"
PORT = int(os.getenv("PORT", "8765"))
MAX_UPLOAD_BYTES = 35 * 1024 * 1024
PART_SPECS_PATH = ROOT / "data" / "processed" / "switching_devices" / "st_part_specs.json"


def json_response(handler: SimpleHTTPRequestHandler, status: int, payload: dict) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def read_part_specs() -> list[dict]:
    if not PART_SPECS_PATH.exists():
        PART_SPECS_PATH.parent.mkdir(parents=True, exist_ok=True)
        PART_SPECS_PATH.write_text("[]\n", encoding="utf-8")
    with PART_SPECS_PATH.open("r", encoding="utf-8") as file:
        data = json.load(file)
    return data if isinstance(data, list) else []


def write_part_specs(items: list[dict]) -> None:
    PART_SPECS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with PART_SPECS_PATH.open("w", encoding="utf-8") as file:
        json.dump(items, file, ensure_ascii=False, indent=2)
        file.write("\n")


def next_part_spec_id(items: list[dict], parent_id: str, part_number: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", f"{parent_id}-{part_number}").strip("-").lower()
    base = f"st-part-{slug or 'spec'}"
    existing = {str(item.get("part_spec_id", "")) for item in items}
    if base not in existing:
        return base
    suffix = 2
    while f"{base}-{suffix}" in existing:
        suffix += 1
    return f"{base}-{suffix}"


def save_extracted_part(result: dict) -> dict:
    items = read_part_specs()
    result["part_spec_id"] = result.get("part_spec_id") or next_part_spec_id(
        items,
        str(result.get("parent_id", "") or result.get("parent_candidate_id", "")),
        str(result.get("part_number", "")),
    )
    items.append(result)
    write_part_specs(items)
    return result


def read_json_body(handler: SimpleHTTPRequestHandler) -> dict:
    content_length = int(handler.headers.get("Content-Length", "0"))
    body = handler.rfile.read(content_length) if content_length else b"{}"
    return json.loads(body.decode("utf-8") or "{}")


def deep_merge(target: dict, patch: dict) -> dict:
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            deep_merge(target[key], value)
        else:
            target[key] = value
    return target


def parse_multipart(content_type: str, body: bytes) -> dict[str, dict[str, object]]:
    match = re.search(r"boundary=(?P<boundary>[^;]+)", content_type)
    if not match:
        raise ValueError("Missing multipart boundary")

    boundary = match.group("boundary").strip().strip('"').encode("utf-8")
    delimiter = b"--" + boundary
    fields: dict[str, dict[str, object]] = {}

    for raw_part in body.split(delimiter):
        part = raw_part.strip()
        if not part or part == b"--":
            continue
        if part.endswith(b"--"):
            part = part[:-2].strip()
        if b"\r\n\r\n" not in part:
            continue

        raw_headers, value = part.split(b"\r\n\r\n", 1)
        value = value.rstrip(b"\r\n")
        headers = raw_headers.decode("utf-8", errors="replace").split("\r\n")
        disposition = next((h for h in headers if h.lower().startswith("content-disposition:")), "")
        name_match = re.search(r'name="([^"]+)"', disposition)
        if not name_match:
            continue

        field_name = name_match.group(1)
        filename_match = re.search(r'filename="([^"]*)"', disposition)
        if filename_match:
            fields[field_name] = {
                "filename": Path(filename_match.group(1)).name,
                "content": value,
            }
        else:
            fields[field_name] = {
                "value": value.decode("utf-8", errors="replace"),
            }

    return fields


def field_value(fields: dict[str, dict[str, object]], name: str, default: str = "") -> str:
    value = fields.get(name, {}).get("value", default)
    return str(value)


def strip_json_fence(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def extraction_prompt(target_part_number: str, parent_context: dict) -> str:
    schema = {
        "data_level": "part",
        "spec_source": "datasheet",
        "parent_id": parent_context.get("parent_id") or None,
        "part_number": target_part_number,
        "company": "STMicroelectronics",
        "component_group": parent_context.get("component_group", ""),
        "device_category": parent_context.get("device_category", ""),
        "product_family": parent_context.get("product_family", ""),
        "display_name": target_part_number,
        "electrical_ratings": {
            "voltage_rating_v": None,
            "current_rating_a": None,
            "rds_on_mohm": None,
            "vce_sat_v": None,
            "power_rating_w": None,
        },
        "switching_characteristics": {
            "total_gate_charge_nc": None,
            "reverse_recovery_charge_nc": None,
            "turn_on_energy_uj": None,
            "turn_off_energy_uj": None,
            "rise_time_ns": None,
            "fall_time_ns": None,
        },
        "thermal_package": {
            "junction_temp_max_c": None,
            "thermal_resistance_jc_c_per_w": None,
            "thermal_resistance_ja_c_per_w": None,
            "package": "",
        },
        "gate_drive": {
            "recommended_gate_voltage_v": "",
            "gate_threshold_voltage_v": None,
            "max_gate_voltage_v": "",
        },
        "applications": [],
        "key_features": [],
        "source": {
            "datasheet_file_name": "",
            "source_pages": [],
            "evidence_text": [],
        },
        "datasheet_status": "ready",
        "review_status": "draft",
    }

    context_note = (
        f"Parent candidate context:\n{json.dumps(parent_context, ensure_ascii=False, indent=2)}\n"
        if parent_context
        else "No parent context provided. Infer component_group and device_category from the datasheet itself.\n"
    )

    return f"""
You are extracting structured semiconductor datasheet specifications.

Target part number: {target_part_number}
{context_note}
Rules:
- Extract datasheet-level specs only for the selected target part number.
- Do not apply values from a different part number, group table row, or package variant unless the datasheet clearly says they apply to the target part.
- If a value is not clearly found, use null for numeric values or an empty string for text.
- Do not guess.
- Include source page numbers and short evidence snippets for extracted values.
- display_name should be set to the part_number value.
- Return JSON only. No markdown fences and no extra commentary.

Return exactly this JSON shape:
{json.dumps(schema, ensure_ascii=False, indent=2)}
"""


def normalize_result(result: dict, target_part_number: str, parent_context: dict, file_name: str) -> dict:
    result["data_level"] = "part"
    result["spec_source"] = "datasheet"
    parent_id = parent_context.get("parent_id") or parent_context.get("parent_candidate_id") or None
    result["parent_id"] = parent_id
    result.pop("parent_candidate_id", None)
    result["part_number"] = target_part_number
    result["display_name"] = result.get("display_name") or target_part_number
    result["company"] = result.get("company") or "STMicroelectronics"
    result["component_group"] = result.get("component_group") or parent_context.get("component_group", "")
    result["device_category"] = result.get("device_category") or parent_context.get("device_category", "")
    result["product_family"] = result.get("product_family") or parent_context.get("product_family", "")
    result["datasheet_status"] = "ready"
    result["review_status"] = result.get("review_status") or "draft"

    source = result.setdefault("source", {})
    source["datasheet_file_name"] = file_name
    source.setdefault("source_pages", [])
    source.setdefault("evidence_text", [])
    return result


def extract_with_gemini(pdf_path: Path, file_name: str, target_part_number: str, parent_context: dict) -> dict:
    env_path = ROOT / ".env.local"
    if load_dotenv is not None:
        load_dotenv(env_path)
    elif env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, value = stripped.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set in .env.local")

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    uploaded_file = None
    try:
        uploaded_file = client.files.upload(file=str(pdf_path))
        response = client.models.generate_content(
            model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
            contents=[uploaded_file, extraction_prompt(target_part_number, parent_context)],
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        result = json.loads(strip_json_fence(response.text or "{}"))
        return normalize_result(result, target_part_number, parent_context, file_name)
    finally:
        if uploaded_file is not None:
            try:
                client.files.delete(name=uploaded_file.name)
            except Exception:
                pass


class DashboardHandler(SimpleHTTPRequestHandler):
    def translate_path(self, path: str) -> str:
        path = unquote(path.split("?", 1)[0].split("#", 1)[0])
        relative = path.lstrip("/") or "dashboard.html"
        return str((ROOT / relative).resolve())

    def do_POST(self) -> None:
        if self.path == "/api/extract-datasheet":
            self.handle_extract_datasheet()
            return
        if self.path == "/api/part-specs/delete":
            self.handle_delete_part_specs()
            return
        if self.path == "/api/part-specs/update":
            self.handle_update_part_spec()
            return
        if self.path == "/api/device-finder":
            self.handle_device_finder()
            return
        json_response(self, 404, {"error": "Not found"})

    def handle_delete_part_specs(self) -> None:
        try:
            payload = read_json_body(self)
            ids = {str(item) for item in payload.get("part_spec_ids", [])}
            if not ids:
                json_response(self, 400, {"error": "part_spec_ids is required"})
                return
            items = read_part_specs()
            kept = [item for item in items if str(item.get("part_spec_id", "")) not in ids]
            deleted = len(items) - len(kept)
            write_part_specs(kept)
            json_response(self, 200, {"deleted": deleted, "part_spec_ids": sorted(ids)})
        except Exception as exc:
            json_response(self, 500, {"error": str(exc)})

    def handle_update_part_spec(self) -> None:
        try:
            payload = read_json_body(self)
            part_spec_id = str(payload.get("part_spec_id", "")).strip()
            patch = payload.get("patch", {})
            if not part_spec_id:
                json_response(self, 400, {"error": "part_spec_id is required"})
                return
            if not isinstance(patch, dict):
                json_response(self, 400, {"error": "patch must be an object"})
                return

            items = read_part_specs()
            for item in items:
                if str(item.get("part_spec_id", "")) == part_spec_id:
                    deep_merge(item, patch)
                    write_part_specs(items)
                    json_response(self, 200, item)
                    return
            json_response(self, 404, {"error": "Part spec not found"})
        except Exception as exc:
            json_response(self, 500, {"error": str(exc)})

    def handle_extract_datasheet(self) -> None:
        if self.path != "/api/extract-datasheet":
            json_response(self, 404, {"error": "Not found"})
            return

        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length <= 0 or content_length > MAX_UPLOAD_BYTES:
            json_response(self, 400, {"error": "Invalid or too-large upload"})
            return

        try:
            body = self.rfile.read(content_length)
            fields = parse_multipart(self.headers.get("Content-Type", ""), body)
            target_part_number = field_value(fields, "target_part_number").strip()
            parent_id = field_value(fields, "parent_id").strip() or field_value(fields, "parent_candidate_id").strip()
            parent_context_raw = field_value(fields, "parent_context", "{}")
            parent_context = json.loads(parent_context_raw or "{}")
            parent_context["parent_id"] = parent_id

            pdf = fields.get("datasheet_pdf", {})
            file_name = str(pdf.get("filename", "")).strip()
            pdf_content = pdf.get("content", b"")

            if not target_part_number:
                json_response(self, 400, {"error": "target_part_number is required"})
                return
            if not file_name or not isinstance(pdf_content, bytes):
                json_response(self, 400, {"error": "datasheet PDF file is required"})
                return
            if not file_name.lower().endswith(".pdf"):
                json_response(self, 400, {"error": "Only PDF files are supported"})
                return

            with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as temp_pdf:
                temp_pdf.write(pdf_content)
                temp_path = Path(temp_pdf.name)

            try:
                result = extract_with_gemini(temp_path, file_name, target_part_number, parent_context)
                result = save_extracted_part(result)
            finally:
                temp_path.unlink(missing_ok=True)

            json_response(self, 200, result)
        except Exception as exc:
            json_response(self, 500, {"error": str(exc)})

    def handle_device_finder(self) -> None:
        """Parse a natural-language device query into filter JSON using Gemini.

        Gemini is ONLY used to extract structured filter parameters from the user query.
        It never searches the dataset or recommends devices directly.
        The actual dataset search happens in the frontend JavaScript.
        """
        try:
            payload = read_json_body(self)
            user_query = str(payload.get("query", "")).strip()
            if not user_query:
                json_response(self, 400, {"error": "query is required"})
                return

            env_path = ROOT / ".env.local"
            if load_dotenv is not None:
                load_dotenv(env_path)
            elif env_path.exists():
                for line in env_path.read_text(encoding="utf-8").splitlines():
                    stripped = line.strip()
                    if not stripped or stripped.startswith("#") or "=" not in stripped:
                        continue
                    key, value = stripped.split("=", 1)
                    os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))

            api_key = os.getenv("GEMINI_API_KEY")
            if not api_key:
                json_response(self, 500, {"error": "GEMINI_API_KEY is not set in .env.local"})
                return

            filter_schema = {
                "component_group": "",
                "device_category": "",
                "min_voltage_rating_v": None,
                "max_voltage_rating_v": None,
                "target_voltage_rating_v": None,
                "min_current_rating_a": None,
                "max_rds_on_mohm": None,
                "datasheet_status": "",
                "application_keyword": "",
                "sort_by": "",
                "sort_order": "",
            }

            prompt = f"""You are a semiconductor device filter extractor.

Your only job is to convert the user query below into a structured JSON filter object.

Rules:
- Return JSON only. No markdown fences. No explanation. No commentary.
- Do NOT recommend devices.
- Do NOT invent specs or part numbers.
- Do NOT answer from general knowledge.
- Only extract filter conditions explicitly stated or clearly implied by the user query.
- If a condition is unclear or not mentioned, leave the field as empty string or null.
- component_group must be one of: discrete, gate_driver, ipm, power_module, or empty string.
- device_category: free text describing the device type (e.g. "SiC MOSFET", "IGBT", "High Voltage MOSFET").
- sort_by must be one of: rds_on_mohm, current_rating_a, voltage_rating_v, or empty string.
- sort_order must be one of: asc, desc, or empty string.
- Voltages in V, currents in A, RDS(on) in mΩ.

User query: {user_query}

Return exactly this JSON shape with no extra keys:
{json.dumps(filter_schema, ensure_ascii=False, indent=2)}
"""

            model_name = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

            # Try new SDK (google-genai) first; fall back to google-generativeai
            try:
                from google import genai as _genai_new
                from google.genai import types as _genai_types
                client = _genai_new.Client(api_key=api_key)
                response = client.models.generate_content(
                    model=model_name,
                    contents=[prompt],
                    config=_genai_types.GenerateContentConfig(
                        response_mime_type="application/json"
                    ),
                )
                raw = strip_json_fence(response.text or "{}")
            except (ImportError, AttributeError):
                # Fallback: use google-generativeai (older SDK)
                import google.generativeai as genai_old  # type: ignore
                genai_old.configure(api_key=api_key)
                model = genai_old.GenerativeModel(
                    model_name,
                    generation_config={"response_mime_type": "application/json"},
                )
                response = model.generate_content(prompt)
                raw = strip_json_fence(response.text or "{}")

            filters = json.loads(raw)

            # Validate / sanitise — keep only known keys, fill missing with defaults
            allowed_keys = set(filter_schema.keys())
            safe_filters = {k: v for k, v in filters.items() if k in allowed_keys}
            for k, default in filter_schema.items():
                safe_filters.setdefault(k, default)

            json_response(self, 200, {"filters": safe_filters})

        except Exception as exc:
            json_response(self, 500, {"error": str(exc)})


if __name__ == "__main__":
    mimetypes.add_type("application/javascript", ".js")
    server = ThreadingHTTPServer((HOST, PORT), DashboardHandler)
    print(f"Serving ST dashboard on http://{HOST}:{PORT}/dashboard.html")
    server.serve_forever()
