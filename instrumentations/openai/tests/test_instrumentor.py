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

import openai
import wrapt

from llm_tracekit.openai import instrumentor as instrumentor_module
from llm_tracekit.openai.instrumentor import OpenAIInstrumentor
from llm_tracekit.openai.utils import generate_server_address_and_port_attributes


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

    instrumentor = OpenAIInstrumentor()
    instrumentor.instrument(
        tracer_provider=tracer_provider, meter_provider=meter_provider
    )
    try:
        assert isinstance(
            vars(openai.resources.chat.completions.Completions)["create"],
            wrapt.FunctionWrapper,
        )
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
