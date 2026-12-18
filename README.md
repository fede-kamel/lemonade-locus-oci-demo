# One agent, a local model and Oracle Cloud, behind one Lemonade server

A [Locus](https://github.com/oracle/locus) agent that runs on a small model served
locally by [Lemonade](https://github.com/lemonade-sdk/lemonade), and on a model in
Oracle Cloud Infrastructure (OCI) Generative AI that Lemonade offloads to. The agent,
its tools and its tasks are identical in every run. Only the model name changes: the
local model, the cloud model, or a Lemonade
[router collection](https://github.com/lemonade-sdk/lemonade/blob/main/docs/dev/router-policy.md)
that picks one of the two for each request.

```
        Locus agent (tools: stock_level, unit_price)
                         |
                         v
                +------------------+
                |  Lemonade Server |   one address, one model list
                |  router policy   |   picks a model for each request
                +------------------+
                   |            |
                   v            v
        local model        cloud offload
        Qwen3.5-2B-GGUF    oci.openai.gpt-4.1-mini
        (your GPU / NPU)   (OCI Generative AI)
```

## What it shows

- Tool-calling agents work against a local model through Lemonade.
- The same agent moves to a cloud model by changing one string.
- With the router collection as the model, Lemonade decides per request: short
  conversations stay local, a long one moves to OCI, and requests marked private
  stay local whatever their length.
- Lemonade holds the cloud key. The agent never sees it.

## Requirements

| Need | Notes |
|---|---|
| Lemonade Server | Built with `cloud install --model`, from [lemonade#4501](https://github.com/lemonade-sdk/lemonade/pull/4501). OCI's OpenAI-compatible endpoint has no model listing, so released builds register 0 models for it. |
| An OCI Generative AI API key | Exported as `LEMONADE_OCI_API_KEY` in the environment of `lemond`. |
| `curl` | `setup.sh` uses it to register the router collection. |
| Python 3.11+ | `pip install -r requirements.txt` |

## Run it

```bash
export LEMONADE_OCI_API_KEY=<your key>   # before starting lemond
./setup.sh                               # pulls the local model, registers OCI and the router
python demo.py --json results/my-run.json
```

`setup.sh` reads `OCI_REGION`, `LOCAL_MODEL`, `CLOUD_MODELS` and `LEMONADE_URL` from the
environment. `demo.py --help` lists the model and address options.

## The router policy

[`router-policy.json`](router-policy.json) registers a router collection named
`user.Stand-Router`. Its rules are checked in order and the first match wins.

| Rule | Matches when | Request goes to |
|---|---|---|
| `private-stays-local` | the request's `metadata` has `consent` set to `denied` | local model |
| `long-conversation-to-cloud` | all the text in the request adds up to 240 bytes or more | OCI model |
| no rule matches | | local model |

240 bytes is far too low for real use. It is set so that three small tasks show both
outcomes. A real policy would put it near the local model's context window.
Lemonade marks router collections as experimental.

## Results

Two runs on an Apple M4 Pro with 48 GB (llama.cpp Metal backend), 18 December 2026,
with `locus-sdk` 6.11.0. Seconds are wall-clock for the whole agent run, including
tool calls. One untimed call warms each model first. Raw rows are in
[`results/`](results), in `macbook-router-run1.json` and `macbook-router-run2.json`.

`router` names the router collection as the model. `private` does the same and adds
`"metadata": {"consent": "denied"}` to every request. "Served by" counts the model
requests behind each task, read from Lemonade's `lemonade_model_requests_total`
counter on `/metrics` before and after the task.

| Where | Task | Run 1 (s) | Run 2 (s) | Tool calls | Served by | Correct |
|---|---|---|---|---|---|---|
| local | one tool | 1.14 | 2.72 | 1 | local 2 | yes |
| local | two tools | 1.93 | 3.15 | 2 | local 2 (run 2: local 3) | yes |
| local | plan | 6.06 | 3.98 | 2 | local 2 | yes |
| cloud | one tool | 1.86 | 1.61 | 1 | cloud 2 | yes |
| cloud | two tools | 2.40 | 2.33 | 2 | cloud 2 | yes |
| cloud | plan | 2.78 | 3.20 | 2 | cloud 2 | yes |
| router | one tool | 2.14 | 1.72 | 1 | local 2 | yes |
| router | two tools | 2.34 | 2.76 | 2 | local 2 | yes |
| router | plan | 3.28 | 3.60 | 2 | local 1, cloud 1 | yes |
| private | one tool | 2.39 | 1.59 | 1 | local 2 | yes |
| private | two tools | 2.42 | 1.82 | 2 | local 2 | yes |
| private | plan | 7.18 | 3.51 | 2 | local 2 | yes |

In the `router` rows the two short tasks never leave the machine. The `plan` task
starts on the local model, which asks for the tools, and its second request, now
carrying the tool results, is past 240 bytes and goes to OCI. In the `private` rows
the same task stays local.

A third run, made while the same machine was compiling, is in
`results/macbook-router-busy-machine.json`. Its timings are not comparable. In it
the local model answered `one tool` in the `private` run without calling the tool
and got it wrong. Every other row was correct. The two runs from 14 December,
before the router was added, are in `macbook-run1.json` and `macbook-run2.json`.

## When Oracle Cloud cannot be reached

The router picks a model for a request and does not move the request to another
model when that one fails. A request it sends to OCI while OCI cannot be reached
comes back from Lemonade as HTTP 500, and the agent run fails once Locus has used
its retries. Locus can put the local model behind the router as a second choice:

```python
from locus.agent import Agent
from locus.models import get_model
from locus.models.fallback import FallbackChain

from demo import stock_level, unit_price

LEMONADE = {"base_url": "http://localhost:13305/api/v1", "api_key": "lemonade"}

model = FallbackChain(
    [
        get_model("openai-compatible:user.Stand-Router", **LEMONADE),
        get_model("openai-compatible:Qwen3.5-2B-GGUF", **LEMONADE),
    ],
    names=["router", "local"],
)
agent = Agent(model=model, tools=[stock_level, unit_price])
```

Measured on 18 December 2026 with the `plan` task, against a router collection whose
cloud candidate pointed at a host name that does not resolve:

| Agent model | Result | Seconds |
|---|---|---|
| router collection | failed after six retries with HTTP 500 | 43.6 |
| router collection, then the local model | correct, both requests served locally | 6.8 |

`demo.py` does not use the fallback, so a cloud failure stays visible in its table.

## What these numbers are not

- Not a benchmark. Three tasks and two runs show that the path works, not how fast it is.
- Not AMD numbers. This machine is an Apple laptop; the point of the setup is to repeat it on Ryzen AI hardware.
- The local model is 2B parameters. It answered these tasks in the two timed runs and missed one in the third; harder ones are where the cloud model earns its place.
- Not a routing recommendation. The size rule is tuned to make this demo show a switch.

## Files

| File | Purpose |
|---|---|
| `demo.py` | The agent, its tools, the tasks, and the table. |
| `setup.sh` | Pulls the local model, registers OCI with Lemonade and registers the router collection. |
| `router-policy.json` | The router collection: two rules over the local and the OCI model. |
| `results/` | Rows from the runs above. |

## Licence

Apache-2.0. See [LICENSE](LICENSE).
