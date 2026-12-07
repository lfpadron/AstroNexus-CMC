# ADR-013 — Padrón independiente de cuentas

Estado: adoptado para F1.3, 6 de diciembre de 2026. Implementa DEC-026; no amplía la decisión institucional.

PersonRecord es la inscripción de una persona en una institución, con UUID y referencia estable. Reutiliza PersonProfile para nombre y teléfono; ese perfil admite `user=NULL`. El correo del padrón es informativo, distinto del correo verificado de autenticación. Ninguna importación crea User, contraseña, membresía, rol o invitación.

El perfil profesional existente admite inscripción de padrón sin membresía. Una comprobación PostgreSQL exige padrón o membresía; cuando ambos existen deben referirse a la misma persona e institución. Se reutilizan Specialty y ProfessionalSpecialty. Los indicadores médico/propietario son informativos y no crean relaciones ni permisos.

Vincular requiere permiso explícito, confirmación, una membresía institucional existente y bloqueo institucional seguido del usuario. Solo se permite pasar de perfil sin cuenta a una cuenta sin otro perfil. Una cuenta con perfil existente se registra reutilizando ese perfil; una coincidencia de nombre o correo no fusiona personas. Si ya existen dos perfiles, se rechaza el conflicto para revisión administrativa. No se sustituyen UUID, contraseñas ni factores. El vínculo no se puede reasignar mediante SQL ordinario.

El padrón conserva contactos primarios opcionales. ContactMethod sigue siendo el contacto informativo de una cuenta bajo sus reglas F1.2; esta fase no importa contactos adicionales de personas sin cuenta. Las especialidades adicionales usan una hoja auxiliar normalizada y el modelo existente. El propietario no médico no requiere especialidad.

Las migraciones anteriores permanecen intactas. Los cambios al guard de identidad se congelan en una migración nueva y se limitan a vínculos nulos que pasan a su identidad definitiva; los restantes campos inmutables y controles administrativos se conservan.
