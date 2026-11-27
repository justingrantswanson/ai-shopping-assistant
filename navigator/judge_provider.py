"""TruLens feedback metrics using a bounded OpenAI Responses API adapter."""
from pydantic import PrivateAttr
from trulens.providers.openai import OpenAI as TruLensOpenAI
from .generation import create_response, parse_response, response_usage


class ResponsesJudgeProvider(TruLensOpenAI):
    _calls: list = PrivateAttr(default_factory=list)

    def _create_chat_completion(self, prompt=None, messages=None, response_format=None,
                                reasoning_effort=None, **kwargs):
        # TruLens owns rubrics and score parsing. This adapter owns transport and usage.
        # Do not forward legacy seed/temperature or unbounded token settings.
        messages = messages or [{"role":"developer", "content":prompt}]
        response = create_response(self.endpoint.client, self.model_engine, messages, response_format)
        self._calls.append(response_usage(response))
        return parse_response(response, response_format)

    def token_usage(self):
        return {key:sum(call[key] for call in self._calls)
                for key in ("input_tokens", "output_tokens")}
