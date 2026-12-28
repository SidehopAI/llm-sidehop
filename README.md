# llm-sidehop

[LLM](https://llm.datasette.io/) plugin for models hosted by [Sidehop](https://sidehop.com/), an OpenAI-compatible API for open models, uncensored ones included.

## Installation

Install this plugin in the same environment as LLM.
```bash
llm install git+https://github.com/SidehopAI/llm-sidehop
```

## Usage

Create a key at [sidehop.com/dashboard/keys](https://sidehop.com/dashboard/keys/) and save it:
```bash
llm keys set sidehop
```
You can also set the `SIDEHOP_API_KEY` environment variable.

Run a prompt:
```bash
llm -m sidehop/glm-5.3 "Three words that rhyme with hop"
```
Or use an uncensored model:
```bash
llm -m sidehop/deepseek-v4.1-flash-1214-uncensored "Write a villain's monologue"
```

List the models with their context length and price:
```bash
llm sidehop models
```
The list comes from Sidehop's API and is cached for an hour. To fetch it again now, run `llm sidehop refresh`.

Tools and schemas work on the models that support them:
```bash
llm -m sidehop/glm-5.3 -T llm_time "What time is it?" --td
llm -m sidehop/glm-5.3 --schema 'name, age int' "Invent a dog"
```

### Zero data retention

Add `-o zdr true` to send a prompt only to providers that keep neither prompts nor answers:
```bash
llm -m sidehop/deepseek-v4.1-flash-1214-uncensored -o zdr true "Summarize this contract" < contract.txt
```
Most models have it. Some cost more with it, and the rest return an error. LLM still logs the prompt on your own machine unless you add `--no-log`. Details are in [Sidehop's docs](https://sidehop.com/docs/api/zero-data-retention/).

### Eco

Four models, including `deepseek-v4.1-flash-1214-uncensored` and `glm-5.4-uncensored`, cost 25% less with `-o service_tier eco`. The request may wait up to two minutes. The DeepSeek one can't combine Eco with `zdr`. For large offline jobs, Sidehop's [Batch API](https://sidehop.com/docs/api/batch/) is half price; this plugin doesn't use it.

## Development

```bash
uv run pytest
```
