"""Génère `src/sendeo/types/_generated.py` depuis `openapi.json`.

uv run python scripts/generate.py           # depuis la copie locale `openapi.json`
uv run python scripts/generate.py --check   # échoue si le fichier généré n'est plus à jour
uv run python scripts/generate.py --url https://api.sendeo.io/v1/openapi.json
                                            # met d'abord à jour la copie locale
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "openapi.json"
OUTPUT = ROOT / "src" / "sendeo" / "types" / "_generated.py"
HEADER = (
    '"""Modèles de l\'API Sendeo, générés depuis `openapi.json` : ne pas modifier à la main\n'
    '(`uv run python scripts/generate.py`)."""\n\n'
)


_REF = "#/components/schemas/"
# Inutiles au client : erreurs, formulaire d'import, corps de requête (le SDK prend des arguments
# nommés) et pages (remplacées par `PageData`). Les objets imbriqués acceptés en entrée
# (`RecipientIn`, `AttachmentIn`, `AbTestIn`, `VariantIn`) restent générés.
_SKIPPED = frozenset(
    {
        "HTTPValidationError",
        "ValidationError",
        "Erreur",
        "Body_import_contacts",
        "SendRequest",
        "ValidateRequest",
        "EventIn",
        "ContactCreate",
        "ContactUpdate",
        "ContactListCreate",
        "ContactListUpdate",
        "ApiTemplateCreate",
        "ApiTemplateUpdate",
        "CampaignCreate",
        "CampaignUpdate",
        "CampaignSchedule",
        "WebhookCreate",
        "WebhookUpdate",
        "MessagePage",
        "ContactPage",
        "CampaignPage",
        "CampaignSendRequest",
        "CampaignRecipientPage",
    }
)

_CONSTRAINTS = frozenset({"minLength", "maxLength", "pattern"})


def _enums(schemas: dict[str, Any]) -> dict[str, list[str]]:
    return {name: s["enum"] for name, s in schemas.items() if "enum" in s}


def _prepare(node: Any, enums: dict[str, list[str]]) -> Any:
    """Adapte le schéma au SDK avant la génération.

    - un champ énuméré devient `Union[Literal[...], str]` : une valeur ajoutée plus tard par l'API
      ne fait pas échouer la lecture des réponses d'une version plus ancienne du SDK ;
    - `format: email` est retiré : le SDK ne valide pas les adresses (l'API le fait) et n'impose
      pas la dépendance `email-validator` ;
    - une chaîne facultative à contraintes (`anyOf: [{type: string, maxLength…}, {type: null}]`)
      devient `type: [string, null]` : sinon le générateur en fait un `RootModel` (`CustomId`), et
      le champ se lit comme un objet au lieu d'une chaîne.
    """
    if isinstance(node, dict):
        ref = node.get("$ref", "")
        if ref.startswith(_REF) and ref[len(_REF) :] in enums:
            values = enums[ref[len(_REF) :]]
            return {"anyOf": [{"type": "string", "enum": values}, {"type": "string"}]}
        branches = node.get("anyOf", [])
        if len(branches) == 2 and {"type": "null"} in branches:
            value = next(b for b in branches if b != {"type": "null"})
            if value.get("type") == "string" and _CONSTRAINTS & value.keys():
                rest = {k: v for k, v in node.items() if k != "anyOf"}
                node = {**value, **rest, "type": ["string", "null"]}
        if node.get("format") == "email":
            node = {k: v for k, v in node.items() if k != "format"}
        return {k: _prepare(v, enums) for k, v in node.items()}
    if isinstance(node, list):
        return [_prepare(v, enums) for v in node]
    return node


def _schemas_only(spec: dict[str, Any]) -> dict[str, Any]:
    schemas = {k: v for k, v in spec["components"]["schemas"].items() if k not in _SKIPPED}
    enums = _enums(schemas)
    models = {k: v for k, v in schemas.items() if k not in enums}
    return {
        "openapi": spec["openapi"],
        "info": {"title": spec["info"]["title"], "version": spec["info"]["version"]},
        "paths": {},
        "components": {"schemas": _prepare(models, enums)},
    }


def _aliases(spec: dict[str, Any]) -> str:
    """Valeurs connues de chaque énumération, pour annoter les paramètres des méthodes."""
    schemas = {k: v for k, v in spec["components"]["schemas"].items() if k not in _SKIPPED}
    lines = ["\n\n# Valeurs connues des énumérations de l'API.\n"]
    for name, values in sorted(_enums(schemas).items()):
        literal = ", ".join(json.dumps(v) for v in values)
        lines.append(f"{name} = Literal[{literal}]\n")
    return "".join(lines)


def generate(spec: dict[str, Any]) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "schema.json"
        target = Path(tmp) / "models.py"
        source.write_text(json.dumps(_schemas_only(spec)), encoding="utf-8")
        subprocess.run(
            [
                sys.executable,
                "-m",
                "datamodel_code_generator",
                "--input",
                str(source),
                "--input-file-type",
                "openapi",
                "--output",
                str(target),
                "--output-model-type",
                "pydantic_v2.BaseModel",
                # Syntaxe compatible avec Python 3.9 (pas de `X | None` ni de `list[...]`).
                "--target-python-version",
                "3.10",
                "--no-use-union-operator",
                "--no-use-standard-collections",
                "--use-annotated",
                "--field-constraints",
                "--enum-field-as-literal",
                "all",
                "--use-double-quotes",
                "--use-schema-description",
                "--use-field-description",
                "--extra-fields",
                "allow",
                "--allow-population-by-field-name",
                "--keep-model-order",
                "--collapse-root-models",
                "--disable-timestamp",
                "--output-datetime-class",
                "datetime",
                "--formatters",
                "ruff-format",
            ],
            check=True,
        )
        code = target.read_text(encoding="utf-8").rstrip("\n") + _aliases(spec)
        names = sorted(
            set(re.findall(r"^class (\w+)\(", code, re.M))
            | set(re.findall(r"^(\w+) = Literal\[", code, re.M))
        )
        exports = "".join(f'    "{name}",\n' for name in names)
        return HEADER + code + f"\n\n__all__ = [\n{exports}]\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", help="schéma à télécharger (met à jour openapi.json)")
    parser.add_argument("--check", action="store_true", help="vérifie sans écrire")
    args = parser.parse_args()

    if args.url:
        with urllib.request.urlopen(args.url, timeout=30) as response:
            spec = json.load(response)
        SPEC.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    code = generate(spec)
    if args.check:
        if OUTPUT.read_text(encoding="utf-8") != code:
            print(f"{OUTPUT.relative_to(ROOT)} n'est plus à jour : lancez scripts/generate.py")
            return 1
        return 0
    OUTPUT.write_text(code, encoding="utf-8")
    print(f"{OUTPUT.relative_to(ROOT)} généré")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
