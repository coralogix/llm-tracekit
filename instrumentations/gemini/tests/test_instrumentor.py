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

import wrapt
from google.genai.models import AsyncModels, Models

from llm_tracekit.gemini import instrumentor as instrumentor_module
from llm_tracekit.gemini.instrumentor import GeminiInstrumentor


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

    instrumentor = GeminiInstrumentor()
    instrumentor.instrument(
        tracer_provider=tracer_provider, meter_provider=meter_provider
    )
    try:
        for owner, name in [
            (cls, name)
            for cls in (Models, AsyncModels)
            for name in ("generate_content", "generate_content_stream", "embed_content")
        ]:
            assert isinstance(vars(owner)[name], wrapt.FunctionWrapper)
    finally:
        instrumentor.uninstrument()
