"""Offline checks for namespace-scoped manifest action validation."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import unittest


MODULE_PATH = Path(__file__).resolve().parents[1] / "snapshot" / "manifest_action.py"
SPEC = importlib.util.spec_from_file_location("manifest_action_under_test", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
manifest_action = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(manifest_action)


def make_reply(document: dict[str, object], *, thought: str = "", command: str = "kubectl apply -f -") -> str:
    thought_block = f"<thought>{thought}</thought>\n" if thought else ""
    body = json.dumps(document)
    return f"{thought_block}<manifest>{body}</manifest>\n<kubectl>{command}</kubectl>"


class ManifestActionTest(unittest.TestCase):
    def test_accepts_allowlisted_namespaced_resources(self):
        examples = [
            ("v1", "ConfigMap", {"data": {"default.conf": "server {}"}}),
            ("v1", "PersistentVolumeClaim", {"spec": {"accessModes": ["ReadWriteOnce"]}}),
            ("v1", "Service", {"spec": {"type": "NodePort", "ports": [{"port": 80}]}}),
        ]

        for api_version, kind, fields in examples:
            with self.subTest(kind=kind):
                document = {
                    "apiVersion": api_version,
                    "kind": kind,
                    "metadata": {"name": "web-api", "namespace": "prod-app"},
                    **fields,
                }
                canonical = manifest_action.parse_manifest_action(make_reply(document))
                self.assertEqual(json.loads(canonical), document)
                self.assertNotIn(": ", canonical)
                self.assertNotIn(", ", canonical)

    def test_accepts_optional_thought_and_canonicalizes_key_order(self):
        reply = (
            "<thought>Use the scoped manifest input.</thought>\n"
            '<manifest>{"metadata":{"namespace":"prod-app","name":"web-api"},'
            '"kind":"Service","apiVersion":"v1","spec":{"type":"ClusterIP"}}'
            "</manifest>\n<kubectl> kubectl apply -f - </kubectl>"
        )

        self.assertEqual(
            manifest_action.parse_manifest_action(reply),
            '{"apiVersion":"v1","kind":"Service","metadata":{"name":"web-api",'
            '"namespace":"prod-app"},"spec":{"type":"ClusterIP"}}',
        )

    def test_rejects_missing_duplicated_and_malformed_blocks(self):
        valid = make_reply(
            {"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"name": "cfg", "namespace": "prod-app"}}
        )
        invalid_replies = [
            "<kubectl>kubectl apply -f -</kubectl>",
            "<manifest>{}</manifest>",
            valid + "\n<manifest>{}</manifest>",
            valid.replace("</kubectl>", "</kubectl><kubectl>kubectl apply -f -</kubectl>"),
            valid.replace("<manifest>", "<manifest><manifest>"),
            valid.replace("</manifest>", ""),
            "extra text\n" + valid,
            valid + "\nextra text",
            "<manifest>{}</manifest><kubectl>kubectl apply -f -",
        ]
        for reply in invalid_replies:
            with self.subTest(reply=reply[:80]), self.assertRaises(ValueError):
                manifest_action.parse_manifest_action(reply)

    def test_accepts_only_the_exact_apply_command(self):
        document = {
            "apiVersion": "v1",
            "kind": "ConfigMap",
            "metadata": {"name": "cfg", "namespace": "prod-app"},
        }
        for command in (
            "kubectl apply -f - --namespace=prod-app",
            "kubectl apply -f -\nkubectl get pods",
            "kubectl apply -f - && echo done",
            "kubectl APPLY -f -",
            "apply -f -",
        ):
            with self.subTest(command=command), self.assertRaises(ValueError):
                manifest_action.parse_manifest_action(make_reply(document, command=command))

    def test_requires_one_valid_json_object_and_rejects_duplicate_keys(self):
        invalid_json = (
            "[]",
            '{"apiVersion":"v1","kind":"ConfigMap","metadata":{"name":"a",'
            '"namespace":"prod-app"}} {"extra":true}',
            "apiVersion: v1",
            '{"apiVersion":"v1","kind":"ConfigMap","kind":"Service",'
            '"metadata":{"name":"cfg","namespace":"prod-app"}}',
            '{"apiVersion":"v1","kind":"ConfigMap","metadata":{"name":"cfg",'
            '"name":"other","namespace":"prod-app"}}',
            '{"apiVersion":"v1","kind":"ConfigMap","metadata":{"name":"cfg",'
            '"namespace":"prod-app"},"data":{"x":NaN}}',
        )
        for body in invalid_json:
            reply = f"<manifest>{body}</manifest><kubectl>kubectl apply -f -</kubectl>"
            with self.subTest(body=body), self.assertRaises(ValueError):
                manifest_action.parse_manifest_action(reply)

    def test_rejects_wrong_namespace_kinds_versions_and_metadata(self):
        base = {
            "apiVersion": "v1",
            "kind": "ConfigMap",
            "metadata": {"name": "cfg", "namespace": "prod-app"},
        }
        invalid_documents = []

        wrong_namespace = {**base, "metadata": {"name": "cfg", "namespace": "default"}}
        invalid_documents.append(wrong_namespace)
        no_namespace = {**base, "metadata": {"name": "cfg"}}
        invalid_documents.append(no_namespace)
        invalid_documents.extend(
            [
                {**base, "kind": "Secret"},
                {"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": "prod-app"}},
                {**base, "apiVersion": "apps/v1"},
                {**base, "metadata": {"namespace": "prod-app"}},
                {**base, "metadata": {"name": "Uppercase", "namespace": "prod-app"}},
                {**base, "metadata": {"name": "a..b", "namespace": "prod-app"}},
                {**base, "metadata": {"name": "a.-b", "namespace": "prod-app"}},
                {**base, "metadata": {"name": "cfg", "namespace": "prod-app", "generateName": "cfg-"}},
                {**base, "status": {"ready": True}},
                {**base, "spec": {}},
            ]
        )

        for document in invalid_documents:
            with self.subTest(document=document), self.assertRaises(ValueError):
                manifest_action.parse_manifest_action(make_reply(document))

    def test_service_type_and_field_shapes_are_bounded(self):
        service = {
            "apiVersion": "v1",
            "kind": "Service",
            "metadata": {"name": "web-api", "namespace": "prod-app"},
            "spec": {"type": "LoadBalancer"},
        }
        bad_shapes = [
            service,
            {
                "apiVersion": "v1",
                "kind": "Service",
                "metadata": {"name": "web-api", "namespace": "prod-app"},
                "spec": "selector: app=web-api",
            },
            {
                "apiVersion": "v1",
                "kind": "ConfigMap",
                "metadata": {"name": "cfg", "namespace": "prod-app", "labels": ["app"]},
            },
        ]
        for document in bad_shapes:
            with self.subTest(document=document), self.assertRaises(ValueError):
                manifest_action.parse_manifest_action(make_reply(document))

    def test_rejects_oversized_manifest(self):
        document = {
            "apiVersion": "v1",
            "kind": "ConfigMap",
            "metadata": {"name": "cfg", "namespace": "prod-app"},
            "data": {"large": "x" * manifest_action.MAX_MANIFEST_BYTES},
        }
        with self.assertRaisesRegex(ValueError, "size limit"):
            manifest_action.parse_manifest_action(make_reply(document))


if __name__ == "__main__":
    unittest.main()
