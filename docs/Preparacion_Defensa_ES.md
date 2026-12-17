# Preparación para la Defensa del Proyecto (Español)

*Documento personal de preparación — no forma parte del paquete de entrega para JLL. Está pensado para que repases el razonamiento detrás de cada decisión antes de una entrevista o conversación de seguimiento, y para reforzar tu entendimiento de las herramientas usadas (Databricks, PySpark, Tableau, Clean Architecture).*

*Todo el contenido técnico de este documento (fórmulas, nombres de columnas, código) se mantiene en inglés porque así vive en el repositorio — solo la explicación está en español, como pediste.*

---

## 1. Cómo usar este documento

No es un guion para memorizar palabra por palabra. Es un banco de respuestas cortas (3–5 frases) a las preguntas que es más probable que te hagan, organizadas por tema. La idea es que puedas responder con seguridad **por qué** tomaste cada decisión y **qué alternativa rechazaste**, porque eso es lo que distingue a un candidato Senior de uno que solo ejecutó un tutorial.

Regla general para defender cualquier decisión: *contexto → opción elegida → opción rechazada → por qué*. Ese orden aparece una y otra vez abajo.

---

## 2. Preguntas y respuestas anticipadas

### A. Sobre el problema y el alcance

**P: ¿Por qué un fondo ficticio de £50M dividido en tres líneas (lanes) en vez de dar dinero directo a las autoridades locales?**
R: Así lo definió el brief: el reparto es por línea de programa (Emisiones, Renovables, Residuos), no por autoridad individual. Mi responsabilidad fue decidir **qué porcentaje** va a cada línea, no cuánto recibe cada municipio — eso ya está implícito en el shortlist de prioridad.

**P: ¿Por qué un shortlist de 10 a 20 autoridades y no las 361?**
R: El brief pide explícitamente un rango de 10–20. Usé el límite superior (20) porque con solo 10 se pierde amplitud geográfica — de hecho, 9 de las 20 autoridades del shortlist final están fuera de Inglaterra (Escocia, Gales, Irlanda del Norte), lo cual hubiera sido mucho más difícil de defender con una lista de 10.

### B. Sobre la arquitectura técnica

**P: Explícame tu pipeline de datos en un minuto.**
R: Es una arquitectura "medallion" en Databricks: Bronze (datos crudos tal cual llegan de DESNZ/Defra), Silver (geografía estandarizada con códigos ONS, limpieza), Gold (métricas per cápita y el Priority Score final). Antes de que Gold se publique hay un gate de QC — si falla, el pipeline no sigue silenciosamente, se detiene. De ahí, un extracto Hyper alimenta el dashboard en Tableau, que publiqué manualmente en Tableau Public porque esa plataforma no tiene API de publicación.

**P: ¿Por qué separaste el código así (`use_cases/` vs `adapters/`)?**
R: Es el principio de Clean Architecture / Dependency Rule: la lógica que decide el Priority Score (`use_cases/compute_priority_index.py`) no importa `pyspark` ni `tableauhyperapi` — son los adaptadores (`adapters/databricks/`, `adapters/tableau/`) los únicos que hablan con esas tecnologías. Esto significa que puedo probar la lógica de negocio con pytest en menos de un segundo, sin cluster y sin licencia de Tableau.

**P: Planeaste una estructura más completa (domain/ports/reporting). ¿Por qué el repo terminó más simple?**
R: Lo digo abiertamente en el Senior Addendum: con 7 días de plazo, decidí no construir la capa de abstracción extra. La regla de dependencia nunca se rompió — solo recorté la capa adicional que habría sido "nice to have" pero no esencial para un assessment de esta duración.

### C. Sobre la metodología (la parte que más te van a cuestionar)

**P: ¿Por qué min-max y no z-score para normalizar?**
R: Min-max lleva todo a una escala 0–1, que un miembro de la junta directiva interpreta de inmediato como "qué tan extrema es esta área". Un z-score obliga a explicar desviaciones estándar antes de que nadie entienda el número. El costo que acepté: es más sensible a un solo valor atípico que comprime la escala — por eso cacé y corregí el caso de Kingston upon Thames antes de confiar en el ranking (ver sección D).

**P: ¿Por qué 40/30/30 (Clima/Renovable/Residuos) y no pesos iguales (33/33/33)?**
R: Clima pesa más porque la reducción de emisiones es el propósito declarado del fondo ("Net Zero Acceleration"). Consideré el 33/33/33 y lo descarté porque trata el desempeño en residuos como si fuera igual de importante que el propósito central del fondo — eso no se sostiene frente a una junta.

**P: Esta es la pregunta más difícil: ¿por qué elegiste la Opción C (40/40/20 → £20M/£20M/£10M) para el reparto en libras, y no A o B?**
R: Esta es la única decisión del proyecto que **no** le atribuyo a la IA — el brief mismo pide que sea mi juicio. Opción A (igualar los pesos del score, 40/30/30) es consistente pero ignora lo que el shortlist realmente necesita. Opción B (seguir la evidencia del shortlist, ~30/56/14) es puramente basada en datos, pero deja a Clima como una porción menor de un fondo que lleva "net zero" en el nombre — difícil de explicar en una conferencia de prensa. La Opción C es un híbrido: Clima se mantiene como prioridad de titular co-igual (40%), y Renovable sube a 40% para responder a la evidencia real del shortlist (que está dominada por brechas de despliegue renovable). Residuos baja a 20% porque es la línea con menor contribución al índice de prioridad del Top 20.
*Nota para ti: tené ambos documentos de las opciones rechazadas (A y B) a la mano — cada una tiene su propio plan de acción completo en el repo, por si te piden explorarlas.*

**P: ¿Qué harías si te pidieran defender la Opción B en vez de la C?**
R: Diría que B es más defendible estadísticamente (sigue la evidencia al pie de la letra) pero más difícil de comunicar políticamente, porque reduce Clima a menos de un tercio del fondo. La fortaleza de C es que balancea propósito declarado con evidencia; su debilidad es que introduce un elemento de juicio que no es 100% derivable de los datos — y lo reconozco así, no lo escondo.

### D. Sobre calidad de datos (QA) — aquí es donde demuestras rigor

**P: ¿Validaste tus números contra algo externo, o solo revisaste que fueran consistentes entre sí?**
R: Los reconcilié contra cifras publicadas: GHG 2024 — 351.7 Mt CO2e (mío) vs 351.0 Mt CO2e publicado por DESNZ (diferencia de 0.2%). Capacidad renovable 2024 — 61.8 GW vs 60.6 GW DESNZ (1.9%, explicado abajo). Residuos 2024/25 — 12.01 Mt vs 12.3 Mt Defra (2.4%).

**P: Esa diferencia de 1.9% en renovables, ¿no te preocupa?**
R: No, porque tiene una explicación de alcance, no un error: mi suma es solo capacidad atribuida a nivel de autoridad local; parte de la capacidad nacional (grandes parques eólicos offshore) no se asigna a una sola autoridad en los datos de origen. Lo documenté explícitamente en vez de ignorarlo.

**P: Cuéntame de un bug real que encontraste y corregiste.**
R: Tres filas de contabilidad a nivel de red eléctrica (ej. "Unallocated electricity NI") tenían `la_code` nulo y estaban inflando los conteos de duplicados/población faltante en `gold_ghg_metrics`. Lo arreglé con un filtro `.filter(F.col("la_code").isNotNull())`, pero deliberadamente en la capa Gold, no en Silver — porque Silver debe preservar la granularidad original de los datos tal como vienen, y es en Gold donde se decide qué entra al análisis final.

**P: Explícame el caso de Kingston upon Thames.**
R: Los datos implicaban cerca de 46 personas por hogar en esa autoridad — obviamente un error de la fuente, no un fenómeno real. Antes de la corrección, Kingston rankeaba #3 en prioridad; después de rastrear y corregir el dato, cayó a #105. Es el ejemplo que más me gusta dar porque muestra que no confío en un ranking solo porque "se ve razonable" — lo rastreo.

**P: ¿Cómo está estructurado tu test suite?**
R: 32 tests en dos niveles: `tests/test_use_cases/` (lógica de negocio pura, sin Spark, corre en ~1 segundo) y `tests/test_adapters/` (I/O real contra Databricks/Tableau). Esa separación es consecuencia directa de la Clean Architecture — si mi lógica de negocio dependiera de Spark, no podría tener un suite que corre en un segundo.

### E. Sobre Tableau y el dashboard

**P: ¿Por qué Tableau Public y no Tableau Server/Cloud?**
R: El brief exige un dashboard público accesible sin login. Tableau Public cumple eso gratis, pero tiene dos limitaciones que documenté: no tiene API de publicación (lo hice manualmente desde Desktop) y no soporta conexiones en vivo, solo extractos — lo cual en realidad me convino porque fuerza un extracto Hyper versionado y reproducible.

**P: ¿Qué limitaciones tiene tu dashboard que un evaluador debería saber?**
R: Las documenté en el Written Summary: el extracto no se actualiza solo (requiere repetir el paso manual de publicación cada vez que cambian los datos Gold), y el tooltip de cada autoridad muestra el desglose por línea pero no el detalle de cada métrica cruda subyacente — ese nivel de detalle vive en el CSV y los notebooks, no en el dashboard.

### F. Sobre el uso de IA (esto te lo van a preguntar directo)

**P: ¿Qué hizo Claude en este proyecto y qué hiciste tú?**
R: Claude me ayudó a generar y depurar código PySpark, estructurar el pipeline medallion, escribir y correr tests, y redactar la documentación a partir de hechos reales que yo verificaba. Lo que **no** delegué: los pesos de prioridad (40/30/30 y el sub-split climático 60/40), el shortlist final (Top 20, y usar el límite superior del rango 10–20), y el reparto en libras entre líneas (40/40/20) — esas tres son mi juicio, documentado explícitamente como tal en el Written Summary.
*Frase exacta que podés citar si te la piden: "The prioritisation weights (40/30/30 and the climate 60/40 sub-split), the final area shortlist (top 20, and the decision to use the full 10–20 range's upper bound), and the £ allocation split across lanes (40/40/20) are my own judgement calls."*

**P: ¿Confiaste ciegamente en lo que la IA generaba?**
R: No — el mismo estándar que aplico a mi propio trabajo lo aplico al uso de IA: todo output generado se re-verifica contra un resultado real o un número independiente antes de aceptarlo. El caso de Kingston es un buen ejemplo: no acepté el ranking "porque se veía bien", lo rastreé hasta la fuente.

### G. Preguntas difíciles / "gotcha"

**P: Si tuvieras un mes en vez de 7 días, ¿qué harías diferente?**
R: Construiría el refresh anual automatizado (ahora mismo es un diseño propuesto, no implementado), agregaría un diccionario de datos formal (ahora mismo es derivable de los comentarios de columna en cada adapter, pero no es un artefacto por sí solo), y probablemente sí construiría la capa `domain/ports/` completa que había planeado originalmente.

**P: ¿Qué parte de tu proyecto es la más débil?**
R: La automatización end-to-end: hoy el refresco de datos y la publicación del dashboard tienen un paso manual cada uno (exportar desde Databricks, publicar desde Tableau Desktop). Lo documenté como limitación conocida, con un diseño propuesto para resolverlo (Databricks Workflow programado + QC gate que falla duro, no solo advierte).

**P: ¿Por qué no usaste [herramienta X] en vez de Databricks/Tableau?**
R: El brief específicamente sugiere Databricks y Tableau como las herramientas esperadas para este rol, y usarlas demuestra que puedo trabajar con el stack real de JLL. Dicho eso, la arquitectura Clean/medallion que usé es independiente de la herramienta — los mismos `use_cases/` funcionarían con otro motor de cómputo.

---

## 3. Resumen de decisiones clave (para repaso rápido antes de entrar)

| Decisión | Elegido | Rechazado | Por qué en una frase |
|---|---|---|---|
| Normalización | Min-max (0–1) | Z-score | Más interpretable para una junta no técnica |
| Pesos de prioridad | Clima 40% / Renovable 30% / Residuos 30% | Pesos iguales 33/33/33 | Clima es el propósito declarado del fondo |
| Tamaño del shortlist | 20 (límite superior de 10–20) | 10 | Amplitud geográfica — 9 de 20 están fuera de Inglaterra |
| Reparto en £ | Opción C: 40/40/20 (£20M/£20M/£10M) | A (40/30/30) y B (~30/56/14) | Balancea propósito declarado con evidencia del shortlist |
| Capa del filtro `la_code` nulo | Gold | Silver | Silver preserva grano original; Gold decide qué entra al análisis |
| Estructura de carpetas | `use_cases/` + `adapters/` plano | `domain/ports/reporting/` completo | Alcance apropiado para 7 días, sin romper la regla de dependencia |
| Plataforma de publicación | Tableau Public (manual) | Tableau Server/Cloud | El brief exige acceso público sin login, gratis |

---

## 4. Videos de YouTube para reforzar las herramientas

*Son recursos de apoyo para entender mejor el "por qué" detrás de cada herramienta — no hace falta verlos completos, con los primeros 15–20 minutos de cada uno ya se entiende el concepto central. Donde no tengo un enlace verificado al 100%, te doy el título exacto y el canal para que lo busques directamente en YouTube (así evitás un link roto o equivocado).*

**Databricks / Arquitectura Medallion**
- *"Rise of the Medallion Mesh — Innovative Data Architecture Solutions"* — canal oficial de **Databricks** en YouTube, ~40 min, presentado por Franco Patano. Explica el patrón Bronze/Silver/Gold y cómo escala en organizaciones grandes. Para vos: concentrate en los primeros 10–15 minutos (la explicación base de las tres capas); la parte de "Data Mesh" es más avanzada de lo que necesitás.
- *"What's Wrong with the Medallion Architecture?"* — también canal oficial de **Databricks**, ~21 min, por Simon Whiteley (CTO de Advancing Analytics). Útil porque te prepara para una pregunta tipo "¿cuáles son las limitaciones de este patrón?" — justo el tipo de pregunta "gotcha" que te pueden hacer.

**PySpark**
- *"PySpark Tutorial for Beginners | Learn PySpark | PySpark Course"* — canal **freeCodeCamp.org**, contenido de Krish Naik, 1h49m. Enlace directo: https://www.youtube.com/watch?v=_C8kWso4ne4 — cubre DataFrames, manejo de valores nulos, groupBy/agregaciones e introducción a Databricks. Te sirve especialmente la parte de DataFrames y groupBy, que es exactamente lo que usás en `silver_cleaning` y `gold_metrics`.

**Tableau**
- Serie de 5 partes *"Tableau Tutorial for Beginners"* del canal **Alex the Analyst** (muy recomendado, canal popular y confiable para analítica): Parte 1 (instalación y primera visualización), Parte 2 (calculated fields y bins — esto es justo lo que necesitás para repasar LOD expressions), Parte 3 (mapas de densidad, gráficos de barra y línea), Parte 4 (joins), Parte 5 (proyecto completo). Buscá el título exacto en YouTube; es una serie publicada bajo ese mismo nombre.
- *"Sharing and Publishing a Tableau Workbook"* — canal **Simon Sez IT**. Cubre exactamente el flujo que hiciste manualmente: publicar a Tableau Public, optimizar el workbook antes de compartir, y la diferencia entre Public/Online/Server. Buscá el título exacto en YouTube.

**Clean Architecture en Python**
- *"Clean Architectures in Python"* — charla de **Leonardo Giordani** en EuroPython (grabación original bajo licencia Creative Commons). Enlace: https://www.youtube.com/watch?v=C7MRkqP5NRI — ~26–30 min. Cubre exactamente el patrón que usaste: entidades, casos de uso (`use_cases/`), y por qué la lógica de negocio no debe depender de frameworks externos. Si te preguntan "¿de dónde sacaste esta idea de arquitectura?", esta charla es la referencia más directa y citable.

---

## 5. Glosario rápido (términos que vas a usar en inglés aunque la conversación sea en español)

- **Medallion architecture**: patrón de capas Bronze/Silver/Gold para ir refinando datos progresivamente.
- **Dependency Rule**: regla de Clean Architecture — las dependencias de código solo apuntan hacia adentro, hacia la lógica de negocio.
- **LOD expression (Level of Detail)**: cálculo en Tableau que opera a un nivel de granularidad distinto al de la vista.
- **Hyper extract**: archivo de datos optimizado de Tableau que alimenta el dashboard publicado.
- **QC gate**: punto de control de calidad en el pipeline que detiene el proceso si los datos no pasan validaciones.
- **Shortlist**: lista corta de autoridades priorizadas (en este caso, el Top 20).
- **Lane** (línea de programa): cada una de las tres categorías del fondo (Emisiones, Renovables, Residuos).
