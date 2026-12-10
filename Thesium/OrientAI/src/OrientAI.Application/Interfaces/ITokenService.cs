using OrientAI.Domain.Enums;

namespace OrientAI.Application.Interfaces;

public interface ITokenService
{
    string GerarToken(Guid usuarioId, string email, string nome, PerfilUsuario perfil);
}
