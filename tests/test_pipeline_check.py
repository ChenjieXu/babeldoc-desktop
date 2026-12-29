"""Fast safeguards for the isolated PDF integration runner; no assets needed."""

import json
import os
import sys
import unittest
from http.client import HTTPConnection
from unittest.mock import patch
from urllib.parse import urlsplit

from scripts import verify_pipeline as pipeline


class PipelineCheckTests(unittest.TestCase):
    def test_offline_guard_allows_loopback_but_blocks_external_dns_and_connect(self):
        for host in ("127.0.0.1", "::1"):
            pipeline.block_network("socket.getaddrinfo", (host, 8080))
            pipeline.block_network("socket.connect", (None, (host, 8080)))
        for event, args in (
            ("socket.getaddrinfo", ("example.invalid", 443)),
            ("socket.connect", (None, ("192.0.2.1", 443))),
            ("socket.sendto", (None, ("192.0.2.1", 53))),
        ):
            with self.assertRaises(RuntimeError):
                pipeline.block_network(event, args)

    def test_parent_never_forwards_provider_or_proxy_environment(self):
        private = {
            "OPENAI_API_KEY": "not-a-secret",
            "HTTPS_PROXY": "http://example.invalid",
        }
        with (
            patch.dict(os.environ, private),
            patch.object(sys, "argv", ["verify_pipeline.py", "--loopback"]),
            patch.object(pipeline.subprocess, "run") as launch,
            self.assertRaises(SystemExit) as exit_status,
        ):
            launch.return_value.returncode = 0
            pipeline.main()
        self.assertEqual(exit_status.exception.code, 0)
        launch.assert_called_once()
        env = launch.call_args.kwargs["env"]
        self.assertFalse(private.keys() & env.keys())
        self.assertEqual(env["HOME"], launch.call_args.kwargs["cwd"])
        self.assertEqual(env["BABELDOC_VERIFY_MODE"], "loopback")
        self.assertEqual(launch.call_args.kwargs["timeout"], 120)

    def test_loopback_checks_authorization_route_and_batch_schema(self):
        with pipeline.loopback_endpoint() as (url, key, seen):
            parsed = urlsplit(url)
            self.assertEqual(parsed.hostname, "127.0.0.1")
            self.assertEqual(parsed.path, "/v1")
            connection = HTTPConnection("127.0.0.1", parsed.port, timeout=3)
            self.addCleanup(connection.close)
            inputs = [
                {"id": 3, "input": "River field report"},
                {"id": 1, "input": "Atlas field report"},
            ]
            body = {
                "model": "offline",
                "messages": [
                    {
                        "role": "user",
                        "content": "## Here is the input:\n" + json.dumps(inputs),
                    }
                ],
            }

            def send(path="/v1/chat/completions", token=key):
                connection.request(
                    "POST",
                    path,
                    json.dumps(body),
                    {
                        "Authorization": "Bearer " + token,
                        "Content-Type": "application/json",
                    },
                )
                response = connection.getresponse()
                return response.status, response.read()

            self.assertEqual(send(token="wrong")[0], 401)
            self.assertEqual(send(path="/wrong")[0], 404)
            body["model"] = "wrong"
            self.assertEqual(send()[0], 400)
            body["model"] = "offline"
            self.assertFalse(seen)
            status, raw = send()
            self.assertEqual(status, 200)
            result = json.loads(json.loads(raw)["choices"][0]["message"]["content"])
            self.assertEqual([item["id"] for item in result], [3, 1])
            self.assertEqual(
                [item["output"] for item in result],
                ["河流记录完成。", "星图记录完成。"],
            )
            self.assertEqual(set(seen), {"Atlas", "River"})
            body["messages"] = []
            self.assertEqual(send()[0], 400)
