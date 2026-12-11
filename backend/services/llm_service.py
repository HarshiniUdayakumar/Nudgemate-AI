
import httpx

LLM_API_URL = "http://127.0.0.1:8080/v1/chat/completions"


async def generate_response(messages: list, temperature: float = 0):
    """
    Sends messages to the local Qwen model
    and returns the generated response.
    """

    payload = {
        "model": "qwen",
        "messages": messages,
        "temperature": temperature,
        "max_tokens": 300
    }

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:

            response = await client.post(
                LLM_API_URL,
                json=payload
            )

            response.raise_for_status()

            result = response.json()

            content = result["choices"][0]["message"]["content"]

            return content

    except httpx.TimeoutException as e:
        raise RuntimeError("Qwen model request timed out.") from e

    except httpx.RequestError as e:
        raise RuntimeError("Cannot connect to the Qwen server.") from e

    except httpx.HTTPStatusError as e:
        raise RuntimeError(
            f"Qwen server returned HTTP {e.response.status_code}."
        ) from e

    except (KeyError, IndexError, TypeError) as e:
        raise RuntimeError("Invalid response received from Qwen.") from e
