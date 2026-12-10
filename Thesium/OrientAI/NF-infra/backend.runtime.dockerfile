# Imagem só de runtime. O publish acontece no laptop (deploy-rapido.sh).
# A t3.medium não roda dotnet restore nem o SDK.
FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY publish/ .
ENV ASPNETCORE_URLS=http://+:8080
ENV ASPNETCORE_ENVIRONMENT=Production
EXPOSE 8080
ENTRYPOINT ["dotnet", "OrientAI.API.dll"]
