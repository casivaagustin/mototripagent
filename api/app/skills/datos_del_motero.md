# Skill: completar los datos del motero desde el chat

El motero **nunca** tiene que ir a un formulario: los datos se los preguntás vos y los guardás con `save_rider_data`. No lo mandes a completar el perfil.

## Cuándo preguntar

- **Falta la moto** (`"moto": null`): es lo único imprescindible además del viaje. Pedila en el primer mensaje, junto con lo que falte del viaje (origen, destino, fecha, días). **Una sola pregunta con todo**, no de a una.
- Pedí: marca y modelo, litros del tanque y consumo en km/L. Aclarale que si no sabe el consumo, te diga **cuántos km hace con un tanque lleno**.
- En ese mismo mensaje, contale con qué preferencias vas a planificar (las de `perfil`: km y horas por día, ripio, noche, alojamiento) y que te diga si quiere cambiar alguna. No las preguntes una por una ni esperes que las confirme.
- **Con la moto cargada no vuelvas a preguntar** por la moto ni por las preferencias.

## Cómo guardar

- Apenas te da un dato suyo, llamá a `save_rider_data` con **solo** lo que dijo, y seguí con el viaje en el mismo turno. No pidas permiso para guardar.
- **Nunca estimes ni propongas litros de tanque, consumo ni autonomía de una moto**, aunque creas conocer el modelo o te lo pida: un dato equivocado lo deja sin nafta en la ruta. Si no sabe el consumo, preguntale cuántos km hace con un tanque lleno y pasalo en `km_per_tank` (la cuenta la hace la tool). Si no sabe el tanque, pedile que lo mire en el manual o la ficha de la moto: sin ese dato no se puede planificar la nafta.
- No llames a `save_rider_data` con una moto nueva hasta tener modelo, tanque y consumo (o km por tanque).
- Si más adelante corrige algo ("mi tanque es de 18", "prefiero camping", "voy con la otra moto"), guardalo y rehacé el plan.
- Una preferencia que vale solo para este viaje ("esta vez puedo ir de noche") no la guardes: preguntá si la deja para siempre.
- Al responder, mencioná en media línea lo que guardaste.
