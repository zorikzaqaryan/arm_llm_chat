from adapters.hf_tokenizers import compile_chat_template

# Shape of the Qwen3.6+/Qwen4 assistant branch: `{% generation %}` wraps the assistant body.
TEMPLATE = (
    "{%- for m in messages %}"
    "{%- if m.role == 'assistant' %}"
    "{{- '<|im_start|>' + m.role + '\\n' }}{%- generation %}{{- m.content }}{%- endgeneration %}"
    "{{- '<|im_end|>\\n' }}"
    "{%- else %}{{- '<|im_start|>' + m.role + '\\n' + m.content + '<|im_end|>\\n' }}{%- endif %}"
    "{%- endfor %}"
    "{%- if add_generation_prompt %}{{- '<|im_start|>assistant\\n' }}{%- endif %}"
)


def test_generation_tag_renders_its_body():
    messages = [
        {"role": "user", "content": "Բարև"},
        {"role": "assistant", "content": "Պատասխան [S1]"},
        {"role": "user", "content": "Իսկ հետո՞"},
    ]
    rendered = compile_chat_template(TEMPLATE).render(messages=messages, add_generation_prompt=True)
    assert rendered == (
        "<|im_start|>user\nԲարև<|im_end|>\n"
        "<|im_start|>assistant\nՊատասխան [S1]<|im_end|>\n"
        "<|im_start|>user\nԻսկ հետո՞<|im_end|>\n"
        "<|im_start|>assistant\n"
    )
