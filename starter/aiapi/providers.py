"""The adapter layer: services talk to a Provider; which model is behind it is a setting."""
from typing import Protocol, Iterator

from .config import Settings
from .retrieval import Passage


class Provider(Protocol):
    """The contract every provider must follow."""

    name: str

    def complete(self, question: str, passages: list[Passage]) -> str:  # returns the answer text
        ...


class MockProvider:
    """Offline, free and predictable: answers from the first passage. Used for learning and tests."""

    name = "mock"

    def complete(self, question: str, passages: list[Passage]) -> str:
        if not passages:
            return "I do not know. I could not find this in the documents."  # honest abstention
        first = passages[0].text.replace("\n", " ")  # the best passage, on one line
        return f"Based on {passages[0].source}: {first[:300]}"  # short grounded answer


class AzureProvider:
    """A real model through Azure OpenAI (needs AZURE_OPENAI_* settings). Not used by the tests."""

    name = "azure"

    def __init__(self, settings: Settings):
        from openai import OpenAI  # imported here so offline users do not need the package

        self.client = OpenAI(base_url=settings.azure_openai_endpoint, api_key=settings.azure_openai_api_key)  # v1 route
        self.model = settings.azure_openai_deployment  # deployment name acts as the model name
        self.timeout = settings.provider_timeout_seconds  # never wait forever

    def complete(self, question: str, passages: list[Passage]) -> str:
        context = "\n\n".join(f"[{p.source}] {p.text}" for p in passages) or "(no documents found)"  # labelled context
        reply = self.client.chat.completions.create(
            model=self.model,
            timeout=self.timeout,
            messages=[
                {"role": "system", "content": "Answer ONLY from the context. If it is not there, say you do not know. Cite the [source]."},
                {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {question}"},
            ],
        )
        return reply.choices[0].message.content or ""


def stream_words(text: str) -> Iterator[str]:
    """Split a finished answer into small pieces so we can demonstrate streaming offline."""
    for word in text.split():
        yield word + " "


def build_provider(settings: Settings) -> Provider:
    """Choose the provider from settings (one switch for the whole app)."""
    if settings.llm_provider == "azure":
        return AzureProvider(settings)  # real model
    return MockProvider()  # default: offline
