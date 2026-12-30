# Copyright Coralogix Ltd.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from types import SimpleNamespace

import wrapt
import azure.ai.projects
import azure.ai.projects.aio

from llm_tracekit.microsoft_foundry import instrumentor as instrumentor_module
from llm_tracekit.microsoft_foundry.instrumentor import MicrosoftFoundryInstrumentor
from llm_tracekit.microsoft_foundry.utils import (
    generate_server_address_and_port_attributes,
)


def test_instrument_with_wrapt_2_signature(
    monkeypatch, tracer_provider, meter_provider
):
    # wrapt 2.x names the first parameter of wrap_function_wrapper `target`
    # (it was `module` in 1.x), so it has to be passed positionally.
    def wrap_function_wrapper(target, name, wrapper):
        return wrapt.wrap_function_wrapper(target, name, wrapper)

    monkeypatch.setattr(
        instrumentor_module, "wrap_function_wrapper", wrap_function_wrapper
    )

    instrumentor = MicrosoftFoundryInstrumentor()
    instrumentor.instrument(
        tracer_provider=tracer_provider, meter_provider=meter_provider
    )
    try:
        for owner, name in [
            (azure.ai.projects.AIProjectClient, "get_openai_client"),
            (azure.ai.projects.aio.AIProjectClient, "get_openai_client"),
        ]:
            assert isinstance(vars(owner)[name], wrapt.FunctionWrapper)
    finally:
        instrumentor.uninstrument()


def test_server_attributes_do_not_depend_on_the_url_type():
    # Newer SDK versions use httpx2, whose URL is not an httpx.URL.
    class Url:
        def __str__(self):
            return "http://localhost:8080/v1/"

    resource = SimpleNamespace(_client=SimpleNamespace(base_url=Url()))

    assert generate_server_address_and_port_attributes(resource) == {
        "server.address": "localhost",
        "server.port": 8080,
    }
