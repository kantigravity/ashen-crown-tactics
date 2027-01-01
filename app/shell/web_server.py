"""HTTP JSON API & Static Asset Server for Ashen Crown Tactics (Imperative Shell)."""
from __future__ import annotations

import json
import mimetypes
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core import battle, tactics  # noqa: E402
from app.core.types import AlignmentChoice, Facing, TacticsError  # noqa: E402
from app.shell.service import TacticsEngineService  # noqa: E402

WEB_DIR = ROOT / "web"
ASSETS_DIR = ROOT / "assets"
BATTLE_ID = "ridge_campaign"


def create_server(host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    svc = TacticsEngineService()
    svc.create_battle(BATTLE_ID)

    class TacticsHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _send_file(self, path: Path) -> None:
            if not path.is_file():
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            ctype, _ = mimetypes.guess_type(str(path))
            if path.suffix == ".glb":
                ctype = "model/gltf-binary"
            data = path.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _read_body(self) -> Dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                return {}
            return json.loads(self.rfile.read(length).decode("utf-8"))

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            if path == "/" or path == "/index.html":
                self._send_file(WEB_DIR / "index.html")
                return
            if path == "/api/state":
                self._send_json(HTTPStatus.OK, svc.serialize_battle(BATTLE_ID))
                return
            if path == "/api/assets":
                rep_p = ASSETS_DIR / "reports" / "asset_validation_report.json"
                con_p = ASSETS_DIR / "reports" / "concept_consistency.json"
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "asset_validation": json.loads(rep_p.read_text(encoding="utf-8")) if rep_p.is_file() else {},
                        "concept_consistency": json.loads(con_p.read_text(encoding="utf-8")) if con_p.is_file() else {},
                    },
                )
                return
            if path.startswith("/assets/"):
                rel = path[len("/assets/"):].lstrip("/")
                target = (ASSETS_DIR / rel).resolve()
                if str(target).startswith(str(ASSETS_DIR.resolve())):
                    self._send_file(target)
                    return
            self.send_error(HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            try:
                body = self._read_body()
                if path == "/api/reset":
                    svc.create_battle(BATTLE_ID)
                elif path == "/api/branch":
                    svc.apply_branch_choice(
                        BATTLE_ID,
                        AlignmentChoice(body["choice"]),
                        str(body.get("key", f"branch_{body['choice']}")),
                    )
                elif path == "/api/move":
                    svc.move_unit(
                        BATTLE_ID,
                        str(body["unit_id"]),
                        int(body["x"]),
                        int(body["y"]),
                        str(body["key"]),
                    )
                elif path == "/api/preview":
                    st = svc.get_battle(BATTLE_ID)
                    attacker = st.unit_map()[str(body["unit_id"])]
                    ab = battle.ABILITY_CATALOG[str(body["ability_id"])]
                    prev = tactics.compute_action_preview(st, attacker, ab, int(body["x"]), int(body["y"]))
                    self._send_json(HTTPStatus.OK, {"preview": prev})
                    return
                elif path == "/api/act":
                    svc.use_ability(
                        BATTLE_ID,
                        str(body["unit_id"]),
                        str(body["ability_id"]),
                        int(body["x"]),
                        int(body["y"]),
                        str(body["key"]),
                    )
                elif path == "/api/end_turn":
                    svc.end_turn(
                        BATTLE_ID,
                        str(body["unit_id"]),
                        Facing(body["facing"]),
                        str(body["key"]),
                    )
                elif path == "/api/ai_turn":
                    svc.run_ai_turn(BATTLE_ID)
                elif path == "/api/rewind":
                    svc.rewind_chronicle(BATTLE_ID, steps=int(body.get("steps", 1)))
                elif path == "/api/equip":
                    svc.equip_loadout_slot(
                        BATTLE_ID,
                        str(body["unit_id"]),
                        str(body["slot"]),
                        str(body["ability_id"]),
                        str(body["key"]),
                    )
                else:
                    self.send_error(HTTPStatus.NOT_FOUND)
                    return
                self._send_json(HTTPStatus.OK, svc.serialize_battle(BATTLE_ID))
            except (TacticsError, KeyError, ValueError) as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})

    return ThreadingHTTPServer((host, port), TacticsHandler)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    server = create_server("127.0.0.1", port)
    print(f"Ashen Crown Tactics server listening on http://127.0.0.1:{port}", flush=True)
    server.serve_forever()
