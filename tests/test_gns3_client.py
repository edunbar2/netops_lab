import unittest
from unittest.mock import patch

import requests

from netops_labs.gns3 import client


class Gns3ClientTests(unittest.TestCase):
    def test_simple_computers_are_created_on_the_server_itself_by_default(self):
        template = {"create_mode": "direct_vpcs", "compute_id": None}
        with patch.object(client, "send_gns3_request") as send:
            client.create_node("http://gns3", "p1", "PC1", template, 0, 0)
        self.assertEqual(send.call_args.kwargs["json"]["compute_id"], "local")

    def test_errors_show_the_reason_that_gns3_gives(self):
        response = requests.Response()
        response.status_code = 409
        response.reason = "Conflict"
        response._content = b'{"message": "Project is locked", "status": 409}'
        text = client.explain_request_error(requests.HTTPError(response=response))
        self.assertEqual(text, "GNS3 API returned HTTP 409: Project is locked")


if __name__ == "__main__":
    unittest.main()
