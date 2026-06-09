1. **Minimal changes**: Only fix the exact error reported. Do not refactor or reorganise unrelated code.
2. **Variable declarations**: Always include `description`, `type`, and a sensible `default` when adding a new Terraform variable.
3. **Naming**: Follow existing naming conventions in the file (snake_case for variables and resources).
4. **No deletions**: Never remove existing variables, outputs, resources, or comments.
5. **Structural integrity**: Do not change resource names, provider blocks, or module sources.
