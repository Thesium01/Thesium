FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src

COPY OrientAI.sln ./
COPY src/OrientAI.API/OrientAI.API.csproj src/OrientAI.API/
COPY src/OrientAI.Application/OrientAI.Application.csproj src/OrientAI.Application/
COPY src/OrientAI.Domain/OrientAI.Domain.csproj src/OrientAI.Domain/
COPY src/OrientAI.Infrastructure/OrientAI.Infrastructure.csproj src/OrientAI.Infrastructure/

RUN dotnet restore src/OrientAI.API/OrientAI.API.csproj

COPY src/ src/
# O csproj aponta quatro níveis acima da API. No layout do container isso cai em /catalog.
COPY catalog/llm-models.json /catalog/llm-models.json
RUN dotnet publish src/OrientAI.API/OrientAI.API.csproj -c Release -o /app --no-restore

FROM mcr.microsoft.com/dotnet/aspnet:8.0 AS runtime
WORKDIR /app
COPY --from=build /app .
ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production
EXPOSE 8080
ENTRYPOINT ["dotnet", "OrientAI.API.dll"]
