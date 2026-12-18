def preserve_draft_precondition(result, generator, request, public):
    # drf-spectacular strips every required property from PATCH components.
    patch = result["components"]["schemas"].get("PatchedDraftUpdateRequest")
    if patch is not None:
        patch["required"] = ["revision"]
    return result
