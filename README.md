# One agent, a local model and Oracle Cloud, behind one Lemonade server

A [Locus](https://github.com/oracle/locus) agent that runs on a small model served
locally by [Lemonade](https://github.com/lemonade-sdk/lemonade), and on a model in
Oracle Cloud Infrastructure (OCI) Generative AI that Lemonade routes to. The agent,
its tools and its tasks are identical in both runs. Only the model name changes.

```
        Locus agent (tools: stock_level, unit_price)
                         |
                         v
                +------------------+
                |  Lemonade Server |   one address, one model list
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
- Lemonade holds the cloud key. The agent never sees it.

## Requirements

| Need | Notes |
|---|---|
| Lemonade Server | Built with `cloud install --model`, from [lemonade#4501](https://github.com/lemonade-sdk/lemonade/pull/4501). OCI's OpenAI-compatible endpoint has no model listing, so released builds register 0 models for it. |
| An OCI Generative AI API key | Exported as `LEMONADE_OCI_API_KEY` in the environment of `lemond`. |
| Python 3.11+ | `pip install -r requirements.txt` |

## Run it

```bash
export LEMONADE_OCI_API_KEY=<your key>   # before starting lemond
./setup.sh                               # pulls the local model, registers OCI
python demo.py --json results/my-run.json
```

`setup.sh` reads `OCI_REGION`, `LOCAL_MODEL` and `CLOUD_MODELS` from the environment.
`demo.py --help` lists the model and address options.

## Results

Two runs on an Apple M4 Pro with 48 GB (llama.cpp Metal backend), 14 December 2026.
Seconds are wall-clock for the whole agent run, including tool calls. One untimed
call warms each model first. Raw rows are in [`results/`](results).

| Where | Task | Run 1 (s) | Run 2 (s) | Tool calls | Correct |
|---|---|---|---|---|---|
| local | one tool | 7.97 | 3.10 | 1 | yes |
| local | two tools | 2.63 | 3.32 | 2 | yes |
| local | plan | 4.25 | 6.70 | 2 | yes |
| cloud | one tool | 2.07 | 1.82 | 1 | yes |
| cloud | two tools | 3.53 | 2.40 | 2 | yes |
| cloud | plan | 3.35 | 3.46 | 2 | yes |

## What these numbers are not

- Not a benchmark. Three tasks and two runs show that the path works, not how fast it is.
- Not AMD numbers. This machine is an Apple laptop; the point of the setup is to repeat it on Ryzen AI hardware.
- The local model is 2B parameters. It answered these tasks; harder ones are where the cloud model earns its place.

## Files

| File | Purpose |
|---|---|
| `demo.py` | The agent, its tools, the tasks, and the table. |
| `setup.sh` | Pulls the local model and registers OCI with Lemonade. |
| `results/` | Rows from the runs above. |

## Licence

Apache-2.0. See [LICENSE](LICENSE).
