#!/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

if [[ -x "${HOME}/.dotnet/dotnet" ]]; then
  export DOTNET_ROOT="${HOME}/.dotnet"
  export PATH="${HOME}/.dotnet:${PATH}"
fi

exec dotnet run --project "${ROOT}/src/OrientAI.EmbeddingProbe/OrientAI.EmbeddingProbe.csproj" -- "$@"
