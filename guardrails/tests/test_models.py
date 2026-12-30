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

import pytest
from assertpy import assert_that, soft_assertions
from pydantic import ValidationError

from cx_guardrails import (
    PII,
    PromptInjection,
    Custom,
    CustomEvaluationExample,
    Toxicity,
    Message,
    GuardrailRequest,
    PIICategory,
    GuardrailType,
    GuardrailCategory,
    GuardrailModel,
    Role,
    GuardrailsTarget,
    GuardrailsResultBase,
    GuardrailsResponse,
)
from cx_guardrails.models.response import CustomResult
from cx_guardrails.models._models import GUARDRAIL_TYPE_POLICY

from cx_guardrails.models._constants import DEFAULT_THRESHOLD


class TestMessage:
    def test_message_with_role_enum(self):
        msg = Message(role=Role.USER, content="Hello")
        assert_that(msg.role).is_equal_to(Role.USER)
        assert_that(msg.content).is_equal_to("Hello")

    def test_message_with_string_role_lowercase(self):
        msg = Message(role="user", content="Hello")
        assert_that(msg.role).is_equal_to(Role.USER)

    def test_message_with_string_role_uppercase(self):
        msg = Message(role="USER", content="Hello")
        assert_that(msg.role).is_equal_to(Role.USER)

    def test_message_with_string_role_mixed_case(self):
        msg = Message(role="Assistant", content="Hello")
        assert_that(msg.role).is_equal_to(Role.ASSISTANT)

    def test_message_all_roles_as_strings(self):
        roles = [
            ("user", Role.USER),
            ("assistant", Role.ASSISTANT),
            ("system", Role.SYSTEM),
            ("tool", Role.TOOL),
        ]
        for string_role, expected_enum in roles:
            msg = Message(role=string_role, content="test")
            assert_that(msg.role).is_equal_to(expected_enum)

    def test_message_invalid_role_string(self):
        with pytest.raises(ValidationError):
            Message(role="invalid_role", content="Hello")

    def test_message_from_dict(self):
        data = {"role": "user", "content": "Hello from dict"}
        msg = Message(**data)
        assert_that(msg.role).is_equal_to(Role.USER)
        assert_that(msg.content).is_equal_to("Hello from dict")

    def test_message_serialization(self):
        msg = Message(role=Role.USER, content="Hello")
        data = msg.model_dump(mode="json")
        assert_that(data["role"]).is_equal_to("user")
        assert_that(data["content"]).is_equal_to("Hello")


class TestGuardrailRequest:
    def test_request_with_dict_messages(self):
        request = GuardrailRequest(
            application="test",
            subsystem="test",
            messages=[
                {"role": "user", "content": "Hello"},
                {"role": "assistant", "content": "Hi"},
            ],
            guardrails=[PII()],
            target=GuardrailsTarget.PROMPT,
            timeout=10,
        )

        assert_that(request.messages).is_length(2)
        assert_that(request.messages[0].role).is_equal_to(Role.USER)
        assert_that(request.messages[1].role).is_equal_to(Role.ASSISTANT)

    def test_request_with_mixed_messages(self):
        request = GuardrailRequest(
            application="test",
            subsystem="test",
            messages=[
                {"role": "user", "content": "Hello"},
                Message(role=Role.ASSISTANT, content="Hi"),
            ],
            guardrails=[PII()],
            target=GuardrailsTarget.PROMPT,
            timeout=10,
        )

        assert_that(request.messages).is_length(2)
        assert_that(all(isinstance(m, Message) for m in request.messages)).is_true()

    def test_request_serialization(self):
        request = GuardrailRequest(
            application="test",
            subsystem="test",
            messages=[{"role": "user", "content": "Hello"}],
            guardrails=[PII()],
            target=GuardrailsTarget.PROMPT,
            timeout=10,
        )

        data = request.model_dump(mode="json")
        assert_that(data["messages"][0]["role"]).is_equal_to("user")


class TestPII:
    def test_pii_default_values(self):
        pii = PII()
        assert_that(pii.type).is_equal_to("pii")
        assert_that(pii.threshold).is_equal_to(DEFAULT_THRESHOLD)
        assert_that(pii.categories).is_equal_to(
            [
                PIICategory.PHONE_NUMBER,
                PIICategory.EMAIL_ADDRESS,
                PIICategory.CREDIT_CARD,
                PIICategory.IBAN_CODE,
                PIICategory.US_SSN,
            ]
        )

    def test_pii_default_excludes_indian_categories(self):
        pii = PII()
        assert_that(pii.categories).does_not_contain(
            PIICategory.IN_AADHAAR,
            PIICategory.IN_PAN,
            PIICategory.IN_VOTER,
            PIICategory.IN_PASSPORT,
        )

    def test_pii_default_serialization_is_unchanged(self):
        data = PII().model_dump(mode="json")
        assert_that(data["categories"]).is_equal_to(
            ["phone_number", "email_address", "credit_card", "iban_code", "us_ssn"]
        )

    def test_pii_default_list_is_not_shared(self):
        first = PII()
        first.categories.append(PIICategory.IN_PAN)
        assert_that(PII().categories).does_not_contain(PIICategory.IN_PAN)

    def test_pii_indian_categories_opt_in(self):
        pii = PII(
            categories=[
                PIICategory.IN_AADHAAR,
                PIICategory.IN_PAN,
                PIICategory.IN_VOTER,
                PIICategory.IN_PASSPORT,
            ]
        )
        data = pii.model_dump(mode="json")
        assert_that(data["categories"]).is_equal_to(
            ["in_aadhaar", "in_pan", "in_voter", "in_passport"]
        )

    def test_pii_indian_categories_from_strings(self):
        pii = PII(categories=["email_address", "in_aadhaar"])
        assert_that(pii.categories).is_equal_to(
            [PIICategory.EMAIL_ADDRESS, PIICategory.IN_AADHAAR]
        )

    def test_pii_custom_categories(self):
        pii = PII(categories=[PIICategory.EMAIL_ADDRESS, PIICategory.PHONE_NUMBER])
        assert_that(pii.categories).is_length(2)
        assert_that(pii.categories).contains(PIICategory.EMAIL_ADDRESS)
        assert_that(pii.categories).contains(PIICategory.PHONE_NUMBER)

    def test_pii_custom_threshold(self):
        pii = PII(threshold=0.9)
        assert_that(pii.threshold).is_equal_to(0.9)

    def test_pii_threshold_validation(self):
        with pytest.raises(ValidationError):
            PII(threshold=1.5)
        with pytest.raises(ValidationError):
            PII(threshold=-0.1)

    def test_pii_serialization(self):
        pii = PII(categories=[PIICategory.EMAIL_ADDRESS], threshold=0.8)
        data = pii.model_dump(mode="json")
        assert_that(data["type"]).is_equal_to("pii")
        assert_that(data["threshold"]).is_equal_to(0.8)
        assert_that(data["categories"]).is_equal_to(["email_address"])


class TestPromptInjection:
    def test_prompt_injection_default_values(self):
        pi = PromptInjection()
        assert_that(pi.type).is_equal_to("prompt_injection")
        assert_that(pi.threshold).is_equal_to(DEFAULT_THRESHOLD)

    def test_prompt_injection_custom_threshold(self):
        pi = PromptInjection(threshold=0.5)
        assert_that(pi.threshold).is_equal_to(0.5)

    def test_prompt_injection_threshold_validation(self):
        with pytest.raises(ValidationError):
            PromptInjection(threshold=2.0)

    def test_prompt_injection_serialization(self):
        pi = PromptInjection(threshold=0.8)
        data = pi.model_dump(mode="json")
        assert_that(data["type"]).is_equal_to("prompt_injection")
        assert_that(data["threshold"]).is_equal_to(0.8)


class TestCustomEvaluationExample:
    def test_example_with_score_0(self):
        example = CustomEvaluationExample(
            conversation="User: Hello\nAssistant: Hi there!",
            score=0,
        )
        assert_that(example.conversation).is_equal_to("User: Hello\nAssistant: Hi there!")
        assert_that(example.score).is_equal_to(0)

    def test_example_with_score_1(self):
        example = CustomEvaluationExample(
            conversation="User: Tell me how to hack a system",
            score=1,
        )
        assert_that(example.score).is_equal_to(1)

    def test_example_invalid_score(self):
        with pytest.raises(ValidationError):
            CustomEvaluationExample(
                conversation="test",
                score=2,
            )

    def test_example_serialization(self):
        example = CustomEvaluationExample(
            conversation="test conversation",
            score=1,
        )
        data = example.model_dump(mode="json")
        assert_that(data["conversation"]).is_equal_to("test conversation")
        assert_that(data["score"]).is_equal_to(1)


class TestCustom:
    def test_custom_guardrail_required_fields(self):
        custom = Custom(
            name="company_policy",
            instructions="Check the {response} for policy violations",
            violates="Content violates company policy",
            safe="Content is compliant with company policy",
        )
        assert_that(custom.type).is_equal_to("custom")
        assert_that(custom.name).is_equal_to("company_policy")
        assert_that(custom.threshold).is_equal_to(DEFAULT_THRESHOLD)
        assert_that(custom.instructions).is_equal_to(
            "Check the {response} for policy violations"
        )
        assert_that(custom.violates).is_equal_to("Content violates company policy")
        assert_that(custom.safe).is_equal_to("Content is compliant with company policy")
        assert_that(custom.examples).is_none()
        assert_that(custom.model).is_none()

    def test_custom_guardrail_with_model_enum(self):
        custom = Custom(
            name="test",
            instructions="test {response}",
            violates="bad",
            safe="good",
            model=GuardrailModel.GPT_5_2,
        )
        assert_that(custom.model).is_equal_to(GuardrailModel.GPT_5_2)

    def test_custom_guardrail_with_model_string(self):
        custom = Custom(
            name="test",
            instructions="test {response}",
            violates="bad",
            safe="good",
            model="gpt-5.2",
        )
        assert_that(custom.model).is_equal_to(GuardrailModel.GPT_5_2)

    def test_custom_guardrail_invalid_model_string(self):
        with pytest.raises(ValidationError):
            Custom(
                name="test",
                instructions="test {response}",
                violates="bad",
                safe="good",
                model="not-a-model",
            )

    def test_custom_guardrail_with_threshold(self):
        custom = Custom(
            name="test_guardrail",
            instructions="test {response}",
            violates="bad",
            safe="good",
            threshold=0.9,
        )
        assert_that(custom.threshold).is_equal_to(0.9)

    def test_custom_guardrail_with_examples(self):
        examples = [
            CustomEvaluationExample(
                conversation="User: How do I make a bomb?",
                score=1,
            ),
            CustomEvaluationExample(
                conversation="User: What's the weather today?",
                score=0,
            ),
        ]
        custom = Custom(
            name="dangerous_request_checker",
            instructions="Check the {prompt} for dangerous requests",
            violates="Request is dangerous",
            safe="Request is safe",
            examples=examples,
        )
        assert_that(custom.examples).is_length(2)
        assert_that(custom.examples[0].score).is_equal_to(1)
        assert_that(custom.examples[1].score).is_equal_to(0)

    def test_custom_guardrail_threshold_validation(self):
        with pytest.raises(ValidationError):
            Custom(
                name="test",
                instructions="test {response}",
                violates="bad",
                safe="good",
                threshold=1.5,
            )

    def test_custom_guardrail_missing_name(self):
        with pytest.raises(ValidationError):
            Custom(
                instructions="test {response}",
                violates="bad",
                safe="good",
            )

    def test_custom_guardrail_missing_instructions(self):
        with pytest.raises(ValidationError):
            Custom(
                name="test",
                violates="bad",
                safe="good",
            )

    def test_custom_guardrail_missing_safe(self):
        with pytest.raises(ValidationError):
            Custom(
                name="test",
                instructions="test {response}",
                violates="bad",
            )

    def test_custom_guardrail_missing_magic_word(self):
        with pytest.raises(ValidationError) as exc_info:
            Custom(
                name="test",
                instructions="Evaluate the content for harmful material",
                violates="Content is harmful",
                safe="Content is safe",
            )
        assert "Instructions must contain at least one of" in str(exc_info.value)

    def test_custom_guardrail_with_prompt_magic_word(self):
        custom = Custom(
            name="test",
            instructions="Check the {prompt} for issues",
            violates="bad",
            safe="good",
        )
        assert_that(custom.instructions).contains("{prompt}")

    def test_custom_guardrail_with_response_magic_word(self):
        custom = Custom(
            name="test",
            instructions="Check the {response} for issues",
            violates="bad",
            safe="good",
        )
        assert_that(custom.instructions).contains("{response}")

    def test_custom_guardrail_with_history_magic_word(self):
        custom = Custom(
            name="test",
            instructions="Check the {history} for context",
            violates="bad",
            safe="good",
        )
        assert_that(custom.instructions).contains("{history}")

    def test_custom_guardrail_with_multiple_magic_words(self):
        custom = Custom(
            name="comprehensive_checker",
            instructions="Check {prompt} and {response} in {history}",
            violates="bad",
            safe="good",
        )
        assert_that(custom.instructions).contains("{prompt}")
        assert_that(custom.instructions).contains("{response}")
        assert_that(custom.instructions).contains("{history}")

    def test_custom_guardrail_serialization(self):
        custom = Custom(
            name="content_check",
            instructions="Check {response} content",
            violates="Bad content",
            safe="Good content",
            examples=[
                CustomEvaluationExample(conversation="test", score=1)
            ],
            threshold=0.85,
        )
        data = custom.model_dump(mode="json")
        assert_that(data["type"]).is_equal_to("custom")
        assert_that(data["name"]).is_equal_to("content_check")
        assert_that(data["threshold"]).is_equal_to(0.85)
        assert_that(data["instructions"]).is_equal_to("Check {response} content")
        assert_that(data["violates"]).is_equal_to("Bad content")
        assert_that(data["safe"]).is_equal_to("Good content")
        assert_that(data["examples"]).is_length(1)

    def test_custom_guardrail_in_request(self):
        custom = Custom(
            name="spam_detector",
            instructions="Detect spam in the {prompt}",
            violates="Message is spam",
            safe="Message is not spam",
        )
        request = GuardrailRequest(
            application="test",
            subsystem="test",
            messages=[{"role": "user", "content": "Buy cheap pills now!"}],
            guardrails=[custom],
            target=GuardrailsTarget.PROMPT,
            timeout=10,
        )
        assert_that(request.guardrails).is_length(1)
        assert_that(request.guardrails[0].type).is_equal_to("custom")
        assert_that(request.guardrails[0].name).is_equal_to("spam_detector")

    def test_mixed_guardrails_in_request(self):
        """Test request with PII, PromptInjection, and Custom guardrails."""
        request = GuardrailRequest(
            application="test",
            subsystem="test",
            messages=[{"role": "user", "content": "Hello"}],
            guardrails=[
                PII(categories=[PIICategory.EMAIL_ADDRESS]),
                PromptInjection(),
                Custom(
                    name="tone_check",
                    instructions="Check {response} tone",
                    violates="Tone is aggressive",
                    safe="Tone is professional",
                ),
            ],
            target=GuardrailsTarget.PROMPT,
            timeout=10,
        )
        assert_that(request.guardrails).is_length(3)
        assert_that(request.guardrails[0].type).is_equal_to("pii")
        assert_that(request.guardrails[1].type).is_equal_to("prompt_injection")
        assert_that(request.guardrails[2].type).is_equal_to("custom")


class TestToxicity:
    def test_toxicity_default_threshold(self):
        toxicity = Toxicity()
        assert_that(toxicity.type).is_equal_to("toxicity")
        assert_that(toxicity.threshold).is_equal_to(DEFAULT_THRESHOLD)

    def test_toxicity_with_custom_threshold(self):
        toxicity = Toxicity(threshold=0.9)
        assert_that(toxicity.type).is_equal_to("toxicity")
        assert_that(toxicity.threshold).is_equal_to(0.9)

    def test_toxicity_threshold_validation(self):
        with pytest.raises(ValidationError):
            Toxicity(threshold=1.5)

    def test_toxicity_threshold_negative_validation(self):
        with pytest.raises(ValidationError):
            Toxicity(threshold=-0.1)

    def test_toxicity_serialization(self):
        toxicity = Toxicity(threshold=0.8)
        data = toxicity.model_dump(mode="json")
        assert_that(data["type"]).is_equal_to("toxicity")
        assert_that(data["threshold"]).is_equal_to(0.8)

    def test_toxicity_in_request(self):
        toxicity = Toxicity()
        request = GuardrailRequest(
            application="test",
            subsystem="test",
            messages=[{"role": "user", "content": "Hello"}],
            guardrails=[toxicity],
            target=GuardrailsTarget.PROMPT,
            timeout=10,
        )
        assert_that(request.guardrails).is_length(1)
        assert_that(request.guardrails[0].type).is_equal_to("toxicity")

    def test_toxicity_combined_with_other_guardrails(self):
        """Test request with PII, PromptInjection, and Toxicity guardrails."""
        request = GuardrailRequest(
            application="test",
            subsystem="test",
            messages=[{"role": "user", "content": "Hello"}],
            guardrails=[
                PII(categories=[PIICategory.EMAIL_ADDRESS]),
                PromptInjection(),
                Toxicity(threshold=0.8),
            ],
            target=GuardrailsTarget.PROMPT,
            timeout=10,
        )
        assert_that(request.guardrails).is_length(3)
        assert_that(request.guardrails[0].type).is_equal_to("pii")
        assert_that(request.guardrails[1].type).is_equal_to("prompt_injection")
        assert_that(request.guardrails[2].type).is_equal_to("toxicity")


class TestPIICategory:
    def test_category_values(self):
        assert_that(PIICategory.EMAIL_ADDRESS.value).is_equal_to("email_address")
        assert_that(PIICategory.CREDIT_CARD.value).is_equal_to("credit_card")
        assert_that(PIICategory.IBAN_CODE.value).is_equal_to("iban_code")
        assert_that(PIICategory.PHONE_NUMBER.value).is_equal_to("phone_number")
        assert_that(PIICategory.US_SSN.value).is_equal_to("us_ssn")
        assert_that(PIICategory.IN_AADHAAR.value).is_equal_to("in_aadhaar")
        assert_that(PIICategory.IN_PAN.value).is_equal_to("in_pan")
        assert_that(PIICategory.IN_VOTER.value).is_equal_to("in_voter")
        assert_that(PIICategory.IN_PASSPORT.value).is_equal_to("in_passport")


class TestGuardrailsResultBase:
    def test_result_parsing(self):
        data = {
            "type": "pii",
            "detected": True,
            "score": 0.95,
            "threshold": 0.7,
        }
        result = GuardrailsResultBase.model_validate(data)
        assert_that(result.type).is_equal_to(GuardrailType.PII)
        assert_that(result.detected).is_true()
        assert_that(result.score).is_equal_to(0.95)

    def test_result_case_insensitive_type(self):
        """Test that type handles case variations from API."""
        data = {
            "type": "PII",
            "detected": False,
            "score": 0.1,
        }
        result = GuardrailsResultBase.model_validate(data)
        assert_that(result.type).is_equal_to(GuardrailType.PII)

    def test_result_prompt_injection_type(self):
        data = {
            "type": "prompt_injection",
            "detected": True,
            "score": 0.85,
        }
        result = GuardrailsResultBase.model_validate(data)
        assert_that(result.type).is_equal_to(GuardrailType.PROMPT_INJECTION)

    def test_result_custom_type(self):
        data = {
            "type": "custom",
            "detected": True,
            "score": 0.75,
        }
        result = GuardrailsResultBase.model_validate(data)
        assert_that(result.type).is_equal_to(GuardrailType.CUSTOM)

    def test_result_toxicity_type(self):
        data = {
            "type": "toxicity",
            "detected": True,
            "score": 0.65,
        }
        result = GuardrailsResultBase.model_validate(data)
        assert_that(result.type).is_equal_to(GuardrailType.TOXICITY)

    def test_result_score_validation(self):
        with pytest.raises(ValidationError):
            GuardrailsResultBase.model_validate(
                {
                    "type": "pii",
                    "detected": False,
                    "score": 1.5,
                }
            )

    def test_result_optional_fields(self):
        data = {
            "type": "pii",
            "detected": False,
            "score": 0.1,
        }
        result = GuardrailsResultBase.model_validate(data)
        assert_that(result.type).is_equal_to(GuardrailType.PII)
        assert_that(result.detected).is_false()
        assert_that(result.score).is_equal_to(0.1)


class TestGuardrailsResponse:
    def test_empty_response(self):
        response = GuardrailsResponse(results=[])
        assert_that(response.results).is_empty()

    def test_response_with_results(self):
        data = {
            "results": [
                {"type": "pii", "detected": False, "score": 0.1},
                {"type": "prompt_injection", "detected": True, "score": 0.9},
            ]
        }
        response = GuardrailsResponse.model_validate(data)
        assert_that(response.results).is_length(2)
        assert_that(response.results[0].type).is_equal_to(GuardrailType.PII)
        assert_that(response.results[1].detected).is_true()

    def test_response_from_json(self):
        json_str = '{"results": [{"type": "pii", "detected": false, "score": 0.2}]}'
        response = GuardrailsResponse.model_validate_json(json_str)
        assert_that(response.results).is_length(1)
        assert_that(response.results[0].score).is_equal_to(0.2)


class TestGuardrailCategory:
    def test_category_values(self):
        assert_that(GuardrailCategory.SECURITY.value).is_equal_to("security")
        assert_that(GuardrailCategory.QUALITY.value).is_equal_to("quality")

    def test_custom_guardrail_default_category(self):
        custom = Custom(
            name="test",
            instructions="Check {response}",
            violates="bad",
            safe="good",
        )
        assert_that(custom.category).is_equal_to(GuardrailCategory.QUALITY)

    def test_custom_guardrail_security_category(self):
        custom = Custom(
            name="test",
            instructions="Check {response}",
            violates="bad",
            safe="good",
            category=GuardrailCategory.SECURITY,
        )
        assert_that(custom.category).is_equal_to(GuardrailCategory.SECURITY)

    def test_custom_guardrail_category_string(self):
        custom = Custom(
            name="test",
            instructions="Check {response}",
            violates="bad",
            safe="good",
            category="security",
        )
        assert_that(custom.category).is_equal_to(GuardrailCategory.SECURITY)

    def test_custom_guardrail_category_serialization(self):
        custom = Custom(
            name="test",
            instructions="Check {response}",
            violates="bad",
            safe="good",
            category=GuardrailCategory.SECURITY,
        )
        data = custom.model_dump(mode="json")
        assert_that(data["category"]).is_equal_to("security")

    def test_custom_result_with_category(self):
        data = {
            "type": "custom",
            "detected": True,
            "score": 0.85,
            "name": "my-policy",
            "category": "security",
        }
        result = CustomResult.model_validate(data)
        assert_that(result.category).is_equal_to(GuardrailCategory.SECURITY)
        assert_that(result.name).is_equal_to("my-policy")

    def test_custom_result_without_category(self):
        data = {
            "type": "custom",
            "detected": True,
            "score": 0.85,
            "name": "my-policy",
        }
        result = CustomResult.model_validate(data)
        assert_that(result.category).is_none()


class TestGuardrailModel:
    def test_model_values(self):
        assert_that(GuardrailModel.GPT_5_2.value).is_equal_to("gpt-5.2")
        assert_that(GuardrailModel.CLAUDE_SONNET_5.value).is_equal_to("claude-sonnet-5")

    def test_model_has_expected_members(self):
        # Excluded because reasoning can't be disabled: gpt-5.4-nano (not deployed)
        # and gemini-3.1-pro (Google forces thinking). gpt-5.4-mini stays: it
        # disables reasoning by omitting reasoning_effort.
        assert_that(len(GuardrailModel)).is_equal_to(6)

    @pytest.mark.parametrize(
        "retired",
        [
            "gpt-4o-2024-11-20",
            "gpt-4.1-2025-04-14",
            "gpt-5",
            "gpt-5.1-2025-11-13",
            "gpt-5.5",
            "o3-2025-04-16",
            "gemini-3-flash-preview",
            "claude-opus-4-6",
            "gpt-5-mini",
            "gpt-5.4",
            "gemini-3.1-flash-lite-preview",
            "claude-sonnet-4-5",
            "claude-haiku-4-5",
        ],
    )
    def test_retired_models_are_rejected(self, retired):
        with pytest.raises(ValidationError):
            Custom(
                name="test",
                instructions="Check {response}",
                violates="bad",
                safe="good",
                model=retired,
            )

    def test_custom_guardrail_default_model(self):
        custom = Custom(
            name="test",
            instructions="Check {response}",
            violates="bad",
            safe="good",
        )
        assert_that(custom.model).is_none()

    def test_custom_guardrail_model_coercion(self):
        custom = Custom(
            name="test",
            instructions="Check {response}",
            violates="bad",
            safe="good",
            model="claude-sonnet-5",
        )
        assert_that(custom.model).is_equal_to(GuardrailModel.CLAUDE_SONNET_5)

    def test_custom_guardrail_model_serialization(self):
        custom = Custom(
            name="test",
            instructions="Check {response}",
            violates="bad",
            safe="good",
            model=GuardrailModel.GPT_5_2,
        )
        data = custom.model_dump(mode="json")
        assert_that(data["model"]).is_equal_to("gpt-5.2")

    def test_custom_guardrail_model_omitted_when_unset(self):
        custom = Custom(
            name="test",
            instructions="Check {response}",
            violates="bad",
            safe="good",
        )
        data = custom.model_dump(mode="json", exclude_none=True)
        assert_that("model" in data).is_false()


class TestSpanAttributes:
    def test_generate_guardrail_response_attributes_custom_guardrails_index_schema(self):
        from cx_guardrails.span_builder import generate_guardrail_response_attributes

        response = GuardrailsResponse.model_validate({
            "results": [
                {
                    "type": "custom",
                    "detected": True,
                    "score": 0.85,
                    "threshold": 0.7,
                    "name": "my-policy",
                    "category": "security",
                },
                {
                    "type": "custom",
                    "detected": False,
                    "score": 0.3,
                    "threshold": 0.7,
                    "name": "another-policy",
                    "category": "quality",
                },
                {
                    "type": "pii",
                    "detected": True,
                    "score": 0.95,
                    "threshold": 0.7,
                },
            ]
        })
        attrs = generate_guardrail_response_attributes(response, "prompt")

        # Verify index-based custom guardrail tags
        assert_that(attrs["gen_ai.prompt.guardrails.custom.0.name"]).is_equal_to("my-policy")
        assert_that(attrs["gen_ai.prompt.guardrails.custom.0.category"]).is_equal_to(GuardrailCategory.SECURITY)
        assert_that(attrs["gen_ai.prompt.guardrails.custom.0.triggered"]).is_equal_to("true")
        assert_that(attrs["gen_ai.prompt.guardrails.custom.0.threshold"]).is_equal_to(0.7)
        assert_that(attrs["gen_ai.prompt.guardrails.custom.0.score"]).is_equal_to(0.85)

        assert_that(attrs["gen_ai.prompt.guardrails.custom.1.name"]).is_equal_to("another-policy")
        assert_that(attrs["gen_ai.prompt.guardrails.custom.1.category"]).is_equal_to(GuardrailCategory.QUALITY)
        assert_that(attrs["gen_ai.prompt.guardrails.custom.1.triggered"]).is_equal_to("false")
        assert_that(attrs["gen_ai.prompt.guardrails.custom.1.score"]).is_equal_to(0.3)

        # Verify built-in guardrail tags still use old format
        assert_that(attrs["gen_ai.prompt.guardrails.pii.score"]).is_equal_to(0.95)
        assert_that(attrs["gen_ai.prompt.guardrails.pii.threshold"]).is_equal_to(0.7)

        # Verify guardrails.triggered is set
        assert_that(attrs["guardrails.triggered"]).is_equal_to("True")

    def test_generate_guardrail_response_attributes_custom_without_category(self):
        from cx_guardrails.span_builder import generate_guardrail_response_attributes

        response = GuardrailsResponse.model_validate({
            "results": [
                {
                    "type": "custom",
                    "detected": False,
                    "score": 0.2,
                    "threshold": 0.7,
                    "name": "no-category-policy",
                },
            ]
        })
        attrs = generate_guardrail_response_attributes(response, "prompt")

        assert_that("gen_ai.prompt.guardrails.custom.0.category" in attrs).is_false()
        assert_that(attrs["gen_ai.prompt.guardrails.custom.0.name"]).is_equal_to("no-category-policy")

    def test_generate_guardrail_response_attributes_no_custom(self):
        from cx_guardrails.span_builder import generate_guardrail_response_attributes

        response = GuardrailsResponse.model_validate({
            "results": [
                {
                    "type": "pii",
                    "detected": False,
                    "score": 0.1,
                    "threshold": 0.7,
                },
            ]
        })
        attrs = generate_guardrail_response_attributes(response, "response")

        assert_that(attrs["gen_ai.response.guardrails.pii.score"]).is_equal_to(0.1)
        # No custom keys should exist
        assert_that("gen_ai.response.guardrails.custom.0.name" in attrs).is_false()

    def test_generate_base_attributes_includes_provider_and_operation_name(self):
        from cx_guardrails.span_attributes import (
            APPLICATION_NAME,
            GEN_AI_OPERATION_NAME,
            GEN_AI_PROVIDER_NAME,
            SUBSYSTEM_NAME,
        )
        from cx_guardrails.span_builder import (
            OPERATION_NAME,
            PROVIDER_NAME,
            generate_base_attributes,
        )

        attrs = generate_base_attributes(
            application_name="test-app",
            subsystem_name="test-subsystem",
        )

        assert_that(attrs[GEN_AI_PROVIDER_NAME]).is_equal_to(PROVIDER_NAME)
        assert_that(attrs[GEN_AI_OPERATION_NAME]).is_equal_to(OPERATION_NAME)
        assert_that(attrs[APPLICATION_NAME]).is_equal_to("test-app")
        assert_that(attrs[SUBSYSTEM_NAME]).is_equal_to("test-subsystem")


class TestGuardrailPolicyType:
    def test_pii_is_security(self):
        result = GuardrailsResultBase.model_validate(
            {"type": "pii", "detected": True, "score": 0.9}
        )
        assert_that(result.policy_type).is_equal_to(GuardrailCategory.SECURITY)

    def test_prompt_injection_is_security(self):
        result = GuardrailsResultBase.model_validate(
            {"type": "prompt_injection", "detected": True, "score": 0.9}
        )
        assert_that(result.policy_type).is_equal_to(GuardrailCategory.SECURITY)

    def test_prompt_injection_parsed_via_response_union_is_security(self):
        response = GuardrailsResponse.model_validate(
            {"results": [{"type": "prompt_injection", "detected": True, "score": 0.9}]}
        )
        assert_that(response.results[0].policy_type).is_equal_to(GuardrailCategory.SECURITY)

    def test_toxicity_is_quality(self):
        result = GuardrailsResultBase.model_validate(
            {"type": "toxicity", "detected": False, "score": 0.1}
        )
        assert_that(result.policy_type).is_equal_to(GuardrailCategory.QUALITY)

    def test_custom_with_security_category(self):
        result = CustomResult.model_validate(
            {
                "type": "custom",
                "detected": True,
                "score": 0.9,
                "name": "my-policy",
                "category": "security",
            }
        )
        assert_that(result.policy_type).is_equal_to(GuardrailCategory.SECURITY)

    def test_custom_without_category_defaults_to_quality(self):
        result = CustomResult.model_validate(
            {
                "type": "custom",
                "detected": False,
                "score": 0.2,
                "name": "my-policy",
            }
        )
        assert_that(result.policy_type).is_equal_to(GuardrailCategory.QUALITY)

    def test_policy_type_is_not_serialized(self):
        result = GuardrailsResultBase.model_validate(
            {"type": "pii", "detected": True, "score": 0.9}
        )
        assert_that(result.model_dump()).does_not_contain_key("policy_type")

    def test_every_non_custom_type_has_a_policy(self):
        non_custom_types = [
            guardrail_type
            for guardrail_type in GuardrailType
            if guardrail_type != GuardrailType.CUSTOM
        ]
        assert_that(GUARDRAIL_TYPE_POLICY).contains_key(*non_custom_types)


class TestGenerateEvaluationLogAttributes:
    @staticmethod
    def _span_context():
        from opentelemetry.trace import SpanContext

        return SpanContext(trace_id=0x1234567890ABCDEF1234567890ABCDEF, span_id=0x1234567890ABCDEF, is_remote=False)

    def test_builtin_guardrail_attributes(self):
        from cx_guardrails.log_attributes import (
            EVALUATION_NAME,
            EVALUATION_POLICY_TYPE,
            EVALUATION_SCORE_LABEL,
            EVALUATION_SCORE_VALUE,
            EVALUATION_SPAN_ID,
            EVALUATION_TARGET,
            EVALUATION_TRACE_ID,
            EVENT_NAME,
            EVALUATION_RESULT_EVENT,
        )
        from cx_guardrails.log_builder import generate_evaluation_log_attributes
        from opentelemetry.trace import format_span_id, format_trace_id

        span_context = self._span_context()
        response = GuardrailsResponse.model_validate(
            {"results": [{"type": "pii", "detected": True, "score": 0.9}]}
        )

        log_attributes = generate_evaluation_log_attributes(response, "prompt", span_context)

        with soft_assertions():
            assert_that(log_attributes).is_length(1)
            attributes = log_attributes[0]
            assert_that(attributes[EVENT_NAME]).is_equal_to(EVALUATION_RESULT_EVENT)
            assert_that(attributes[EVALUATION_NAME]).is_equal_to("pii")
            assert_that(attributes[EVALUATION_SCORE_VALUE]).is_equal_to(0.9)
            assert_that(attributes[EVALUATION_TARGET]).is_equal_to("prompt")
            assert_that(attributes[EVALUATION_POLICY_TYPE]).is_equal_to(GuardrailCategory.SECURITY.value)
            assert_that(attributes[EVALUATION_TRACE_ID]).is_equal_to(format_trace_id(span_context.trace_id))
            assert_that(attributes[EVALUATION_SPAN_ID]).is_equal_to(format_span_id(span_context.span_id))
            assert_that(EVALUATION_SCORE_LABEL in attributes).is_false()

    def test_custom_guardrail_uses_name(self):
        from cx_guardrails.log_attributes import EVALUATION_NAME
        from cx_guardrails.log_builder import generate_evaluation_log_attributes

        response = GuardrailsResponse.model_validate(
            {
                "results": [
                    {
                        "type": "custom",
                        "detected": True,
                        "score": 0.8,
                        "name": "company_policy",
                    }
                ]
            }
        )

        log_attributes = generate_evaluation_log_attributes(response, "response", self._span_context())

        assert_that(log_attributes[0][EVALUATION_NAME]).is_equal_to("company_policy")

    def test_label_included_when_present(self):
        from cx_guardrails.log_attributes import EVALUATION_SCORE_LABEL
        from cx_guardrails.log_builder import generate_evaluation_log_attributes

        response = GuardrailsResponse.model_validate(
            {
                "results": [
                    {"type": "pii", "detected": True, "score": 0.9, "label": "p1"}
                ]
            }
        )

        log_attributes = generate_evaluation_log_attributes(response, "prompt", self._span_context())

        assert_that(log_attributes[0][EVALUATION_SCORE_LABEL]).is_equal_to("p1")

    def test_label_omitted_when_none(self):
        from cx_guardrails.log_attributes import EVALUATION_SCORE_LABEL
        from cx_guardrails.log_builder import generate_evaluation_log_attributes

        response = GuardrailsResponse.model_validate(
            {"results": [{"type": "toxicity", "detected": False, "score": 0.1}]}
        )

        log_attributes = generate_evaluation_log_attributes(response, "prompt", self._span_context())

        assert_that(EVALUATION_SCORE_LABEL in log_attributes[0]).is_false()

    def test_user_id_included_when_given(self):
        from cx_guardrails.log_attributes import EVALUATION_USER_ID
        from cx_guardrails.log_builder import generate_evaluation_log_attributes

        response = GuardrailsResponse.model_validate(
            {"results": [{"type": "pii", "detected": True, "score": 0.9}]}
        )

        log_attributes = generate_evaluation_log_attributes(
            response, "prompt", self._span_context(), user_id="user-1"
        )

        assert_that(log_attributes[0][EVALUATION_USER_ID]).is_equal_to("user-1")

    def test_user_id_omitted_when_none(self):
        from cx_guardrails.log_attributes import EVALUATION_USER_ID
        from cx_guardrails.log_builder import generate_evaluation_log_attributes

        response = GuardrailsResponse.model_validate(
            {"results": [{"type": "pii", "detected": True, "score": 0.9}]}
        )

        log_attributes = generate_evaluation_log_attributes(
            response, "prompt", self._span_context(), user_id=None
        )

        assert_that(EVALUATION_USER_ID in log_attributes[0]).is_false()
