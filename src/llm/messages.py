def build_messages(system_prompt, user_message):
    return [
        {
            "role": "system",
            "content": system_prompt,
        },
        {"role": "user", "content": user_message},
    ]
