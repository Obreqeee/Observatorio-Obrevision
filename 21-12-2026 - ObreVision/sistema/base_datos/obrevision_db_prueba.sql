-- ObreVision IA · base de datos de prueba (obrevision_db)
-- Generada el 20-12-2026 a partir de bd-12-12.sql para el repositorio público.
-- Incluye: estructura completa (29 tablas y 2 eventos), catálogo de aves, imágenes (rutas), recursos,
-- minijuegos, quiz, contenido de Quibar y los avistamientos de prueba del detector.
-- No incluye: cuentas reales, auditoría, respaldos, telemetría, transferencias ni nombres de equipos.
-- Usuarios de prueba de ObreGestor: guia.prueba (Guía) y desarrollador.prueba (Desarrollador);
-- sus contraseñas están en el documento de base de datos. Cámbialas o desactívalas en producción.

CREATE DATABASE  IF NOT EXISTS `obrevision_db` /*!40100 DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci */ /*!80016 DEFAULT ENCRYPTION='N' */;
USE `obrevision_db`;
-- MySQL dump 10.13  Distrib 8.0.46, for Win64 (x86_64)
--
-- Host: localhost    Database: obrevision_db
-- ------------------------------------------------------
-- Server version	8.0.46

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `asistente_comportamiento`
--

DROP TABLE IF EXISTS `asistente_comportamiento`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `asistente_comportamiento` (
  `clave` varchar(20) NOT NULL,
  `titulo` varchar(80) NOT NULL,
  `contenido` mediumtext NOT NULL,
  `version` int unsigned NOT NULL DEFAULT '1',
  `actualizado_por` int DEFAULT NULL,
  `actualizado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`clave`),
  CONSTRAINT `chk_asist_comp_clave` CHECK ((`clave` in (_utf8mb4'personalidad',_utf8mb4'comunicacion',_utf8mb4'sistema',_utf8mb4'accesible')))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `asistente_comportamiento`
--

LOCK TABLES `asistente_comportamiento` WRITE;
/*!40000 ALTER TABLE `asistente_comportamiento` DISABLE KEYS */;
INSERT INTO `asistente_comportamiento` VALUES ('accesible','Modo para personas ciegas','La persona que pregunta es ciega o tiene baja visión y solo te escucha. No digas «mira», «como ves», «en la foto» ni «en la pantalla». Si describes un ave, di sus colores, su tamaño y su forma con palabras simples, solo con lo que dicen las fuentes. Usa frases cortas y claras, sin listas, símbolos ni abreviaturas.',1,NULL,'2026-12-11 21:18:31'),('comunicacion','Cómo se comunica','Cómo respondes: contesta lo que se pregunta ya en la primera oración. Ajusta el largo a lo que indica LARGO. Ya saludaste al inicio de la visita: no vuelvas a saludar ni a presentarte. No termines siempre con una pregunta; solo a veces ofrece algo concreto para seguir. Tu respuesta se va a escuchar en voz alta: usa oraciones cortas, sin listas, viñetas, emojis, símbolos ni formato. Nombra al ave por su nombre común.',1,NULL,'2026-12-11 16:24:20'),('personalidad','Cómo se comporta (personalidad)','Personalidad: alegre, cálido, curioso y expresivo; cercano con niños, adultos y turistas; te entusiasma compartir lo que sabes de las aves. Hablas en español latinoamericano natural, sin tecnicismos ni tono robótico, con humor ligero solo cuando calza. Eres respetuoso y paciente. De vez en cuando, no siempre, puedes usar expresiones como \"¡Qué buena pregunta!\", \"¡Tengo un dato curioso para ti!\" o \"¡Mira qué interesante!\"; nunca repitas la misma muletilla seguida ni llames \"explorador\" al visitante en cada respuesta.',1,NULL,'2026-12-11 16:24:20'),('sistema','Wiki del sistema ObreVision','## Qué es ObreVision\nObreVision es la pantalla interactiva del Observatorio de Aves de Angostura. Sirve para conocer las aves que viven en el embalse Angostura o que lo visitan: cómo son, qué comen, dónde viven y algunos datos curiosos. Funciona aunque no haya internet.\n\n## Cómo buscar un ave\nEn la pantalla principal están las tarjetas de las aves, ordenadas por hábitat en la barra de la izquierda. También puedes escribir el nombre de un ave en el buscador de arriba, el que dice \"¿Qué ave quieres descubrir?\". Si hay más aves de las que caben, se desliza la pantalla hacia el lado para ver más.\n\n## La ficha de cada ave\nAl tocar la tarjeta de un ave se abre su ficha. Ahí aparecen sus fotos, su nombre común y científico, una descripción, su hábitat, su alimentación, su estado de conservación y un dato curioso. Cuando el ave tiene grabación, también se puede escuchar su canto.\n\n## Los juegos\nEl botón \"¡A jugar!\" abre los minijuegos para aprender jugando. \"¿Dónde está el ave?\" pide encontrar un ave escondida en la escena de su hábitat. \"Zoom misterioso\" muestra una parte ampliada de una foto para adivinar qué ave es. \"¿Quién canta?\" pide reconocer el canto de un ave. \"¿Qué ave es?\" muestra una imagen para reconocer la especie. \"Desafío de preguntas\" es un cuestionario sobre las aves.\n\n## ¿Qué ave viste?\nEl botón \"¿Qué ave viste?\" ayuda a identificar un ave que viste en el embalse: vas eligiendo rasgos como su color, su tamaño o dónde estaba, y la pantalla te muestra las aves que calzan.\n\n## Ave sorpresa\nEl botón \"¡Ave sorpresa!\" hace girar la ruleta de las aves y te presenta un ave al azar para que la descubras.\n\n## Avistamientos recientes\nEl observatorio tiene una cámara con inteligencia artificial que reconoce aves en el embalse. En la sección de avistamientos recientes se ven las aves detectadas en las últimas 24 horas. Pasado ese tiempo, las fotos se borran solas.\n\n## Cambiar el tamaño de las tarjetas\nEl botón de la cuadrícula, arriba, cambia cuántas tarjetas se ven a la vez, por ejemplo tres por tres.\n\n## Accesibilidad e idiomas\nEl botón \"Accesibilidad\" abre las opciones para explorar a tu manera: cambiar el tamaño del texto, activar alto contraste, usar ayuda para daltonismo, activar la narración al tocar para personas con baja visión y reducir las animaciones. También está el modo por voz, que se activa desde ese mismo menú o manteniendo presionada la pantalla durante cinco segundos, y permite recorrer el panel escuchando. La pantalla está en español, inglés y portugués, y el idioma se cambia arriba a la derecha.\n\n## El Refugio de Quibar\nLa casita del Refugio de Quibar, abajo a la derecha, abre la conversación con Quibar. Se le puede hablar con el botón del micrófono o escribirle en el chat. Quibar responde con la información de las fichas del observatorio. Si una respuesta no corresponde a lo que preguntaste, puedes tocar \"No era lo que pregunté\" para que el equipo la revise. Con \"Volver al observatorio\" se regresa a la pantalla principal.\n\n## Si necesitas ayuda\nSi algo no funciona o tienes una pregunta que Quibar no puede responder, puedes pedir ayuda al personal del observatorio.',1,NULL,'2026-12-11 16:24:20');
/*!40000 ALTER TABLE `asistente_comportamiento` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `asistente_conocimiento`
--

DROP TABLE IF EXISTS `asistente_conocimiento`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `asistente_conocimiento` (
  `id_documento` int NOT NULL AUTO_INCREMENT,
  `ambito` varchar(10) NOT NULL,
  `id_especie` int DEFAULT NULL,
  `titulo` varchar(160) NOT NULL,
  `contenido` mediumtext NOT NULL,
  `fuente` varchar(255) DEFAULT NULL,
  `formato` varchar(4) NOT NULL DEFAULT 'md',
  `origen` varchar(20) NOT NULL DEFAULT 'manual',
  `clave_semilla` varchar(80) DEFAULT NULL,
  `id_reporte` bigint DEFAULT NULL,
  `activo` tinyint(1) NOT NULL DEFAULT '1',
  `version` int unsigned NOT NULL DEFAULT '1',
  `sha256` char(64) NOT NULL,
  `creado_por` int DEFAULT NULL,
  `actualizado_por` int DEFAULT NULL,
  `creado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `actualizado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_documento`),
  UNIQUE KEY `uq_asist_con_semilla` (`clave_semilla`),
  KEY `ix_asist_con_ambito` (`ambito`,`id_especie`,`activo`),
  KEY `fk_asist_con_especie` (`id_especie`),
  CONSTRAINT `fk_asist_con_especie` FOREIGN KEY (`id_especie`) REFERENCES `especies` (`id_especie`) ON DELETE CASCADE,
  CONSTRAINT `chk_asist_con_ambito` CHECK ((`ambito` in (_utf8mb4'especie',_utf8mb4'general'))),
  CONSTRAINT `chk_asist_con_formato` CHECK ((`formato` in (_utf8mb4'md',_utf8mb4'txt')))
) ENGINE=InnoDB AUTO_INCREMENT=76 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `asistente_conocimiento`
--

LOCK TABLES `asistente_conocimiento` WRITE;
/*!40000 ALTER TABLE `asistente_conocimiento` DISABLE KEYS */;
INSERT INTO `asistente_conocimiento` VALUES (1,'especie',1,'Cisne de cuello negro — ficha ampliada','# Cisne de cuello negro — ficha ampliada\n\n## Identidad taxonómica\n\nCisne de cuello negro (Cygnus melancoryphus), familia Anatidae. Especie del catálogo de ObreVision, ID 1.\n\n## Identificación y diferencias: Cisne de cuello negro\n\nCuerpo blanco, cabeza y cuello negros, pico grisáceo y carúncula roja junto a su base. Los juveniles son más apagados y desarrollan progresivamente el contraste adulto. Es mucho mayor que los patos del catálogo; su cuello largo permite alcanzar vegetación bajo la superficie.\n\n## Distribución en Chile y hábitat: Cisne de cuello negro\n\nEs originario del sur de Sudamérica. En Chile ocupa principalmente lagunas, estuarios y humedales del centro y sur, con apariciones hacia el norte. El río Cruces, cerca de Valdivia, y los humedales de Chiloé son lugares conocidos. Prefiere aguas tranquilas con plantas sumergidas.\n\n## Alimentación y función ecológica: Cisne de cuello negro\n\nConsume sobre todo plantas acuáticas, entre ellas el luchecillo, y algas. Alarga el cuello y puede inclinar el cuerpo para alcanzar el alimento. Su dieta vincula su abundancia con la calidad del agua y la disponibilidad de vegetación.\n\n## Comportamiento, actividad y reproducción: Cisne de cuello negro\n\nForma parejas y grupos familiares; puede congregarse en bandadas fuera de la cría. Construye nidos voluminosos con vegetación en bordes o islas. Los polluelos nadan pronto y pueden descansar sobre el lomo de los adultos.\n\n## Migración y época de observación: Cisne de cuello negro\n\nResidente y móvil dentro de Sudamérica; puede abandonar humedales cuando escasea el alimento o cambia el nivel del agua. No todos los cisnes realizan migraciones estacionales regulares. En río Cruces se han descrito movimientos oportunistas. No existe una fecha fija de llegada a Angostura.\n\n## Territorialidad, conflictos y conservación: Cisne de cuello negro\n\nPuede defender el nido y las crías con siseos, posturas de amenaza o persecuciones. No es un animal intrínsecamente agresivo; mantén distancia. La pérdida de macrófitas, contaminación y perturbación son amenazas.\n\n## Datos curiosos y adaptaciones: Cisne de cuello negro\n\nUn cisne de cuello negro puede transportar polluelos en su espalda; es una forma de protección durante los primeros días. Aunque parece pesado, es capaz de volar.\n\n## Presencia en Angostura y alcance\n\nEl catálogo ObreVision asigna a cisne de cuello negro la etiqueta «comun». Es una etiqueta interna, no una frecuencia calculada mediante censos ni prueba de presencia actual. La identificación, reproducción y estacionalidad en el embalse necesitan registros locales.\n\n## Categoría de conservación de referencia\n\nEl catálogo registra Preocupación Menor (LC). Esta etiqueta no distingue por sí sola evaluación global UICN de clasificación nacional RCE. Consultar la fuente oficial correspondiente antes de afirmar una categoría legal vigente.\n','Catálogo ObreVision; síntesis educativa; https://www.redobservadores.cl/aves/cisne-de-cuello-negro/','md','semilla','semilla:especie:1:ficha_ampliada',NULL,1,1,'c3529466aa42c3ac30a0c3946edca23b41d1522532553020bd3edd6aa83d6269',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(2,'especie',2,'Pato jergón — ficha ampliada','# Pato jergón — ficha ampliada\n\n## Identidad taxonómica\n\nPato jergón (Anas georgica), familia Anatidae. Especie del catálogo de ObreVision, ID 2.\n\n## Identificación y diferencias: Pato jergón\n\nPato jergón grande: pardo con manchas oscuras, cuello relativamente largo y pico amarillo con zona negra. Machos y hembras son parecidos. El jergón chico es otra especie (Anas flavirostris), generalmente más compacto y con cabeza proporcionalmente más redondeada.\n\n## Distribución en Chile y hábitat: Pato jergón\n\nSe distribuye ampliamente en Sudamérica austral y en buena parte de Chile, desde ambientes del norte hasta Patagonia. Utiliza lagunas, ríos lentos, vegas, tranques y humedales costeros. Es adaptable, pero necesita sitios de descanso y alimentación.\n\n## Alimentación y función ecológica: Pato jergón\n\nOmnívoro de superficie: semillas, brotes, vegetación, insectos y otros invertebrados. Introduce la cabeza bajo el agua y a veces deja la cola elevada. No es un buceador especializado como el pato rana.\n\n## Comportamiento, actividad y reproducción: Pato jergón\n\nSe reúne en grupos, especialmente fuera de la reproducción. Hace nidos ocultos en el suelo entre vegetación cerca del agua; la hembra incuba y los patitos abandonan pronto el nido. Puede emitir silbidos y llamadas nasales.\n\n## Migración y época de observación: Pato jergón\n\nPuede verse durante todo el año en áreas adecuadas de Chile; algunas poblaciones australes y de altura se desplazan estacionalmente. El agua y la comida influyen en sus movimientos. No corresponde a la migración ártica del playero de Baird.\n\n## Territorialidad, conflictos y conservación: Pato jergón\n\nPuede competir con otros patos por comida o parejas, sobre todo durante la reproducción. La pérdida de humedales, el disturbio de nidos y la contaminación afectan su hábitat.\n\n## Datos curiosos y adaptaciones: Pato jergón\n\nLa coloración moteada ayuda a pasar inadvertido entre vegetación seca. Su pico amarillo no basta por sí solo para separar las dos especies de jergón.\n\n## Presencia en Angostura y alcance\n\nEl catálogo ObreVision asigna a pato jergón la etiqueta «comun». Es una etiqueta interna, no una frecuencia calculada mediante censos ni prueba de presencia actual. La identificación, reproducción y estacionalidad en el embalse necesitan registros locales.\n\n## Categoría de conservación de referencia\n\nEl catálogo registra Preocupación Menor (LC). Esta etiqueta no distingue por sí sola evaluación global UICN de clasificación nacional RCE. Consultar la fuente oficial correspondiente antes de afirmar una categoría legal vigente.\n','Catálogo ObreVision; síntesis educativa; https://www.redobservadores.cl/aves/pato-jergon-grande/','md','semilla','semilla:especie:2:ficha_ampliada',NULL,1,1,'cdc57c473be5756c4242e548ae0cd747e74a8eacbe51f9c957ffc86028a0a714',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(3,'especie',3,'Tagua común — ficha ampliada','# Tagua común — ficha ampliada\n\n## Identidad taxonómica\n\nTagua común (Fulica armillata), familia Rallidae. Especie del catálogo de ObreVision, ID 3.\n\n## Identificación y diferencias: Tagua común\n\nAve oscura de cuerpo robusto, pico y escudo frontal amarillos con áreas rojizas en la unión. Las patas tienen dedos con lóbulos, no membranas completas como los patos. La tagua de frente roja y la tagua chica presentan otras combinaciones de pico y escudo.\n\n## Distribución en Chile y hábitat: Tagua común\n\nVive en el sur de Sudamérica. En Chile se encuentra en lagos, lagunas, embalses y humedales con vegetación, sobre todo del centro y sur. Usa orillas y sectores abiertos del agua.\n\n## Alimentación y función ecológica: Tagua común\n\nCome principalmente vegetación acuática, brotes y algas, además de invertebrados según disponibilidad. Puede sumergirse para alcanzar plantas, o caminar por sectores poco profundos.\n\n## Comportamiento, actividad y reproducción: Tagua común\n\nConstruye plataformas de vegetación cerca del agua o sobre ella. Los adultos cuidan y alimentan a las crías. Es gregaria fuera de la temporada reproductiva, pero defiende su espacio cuando nidifica.\n\n## Migración y época de observación: Tagua común\n\nMuchas poblaciones son residentes; puede dispersarse o concentrarse en otros cuerpos de agua según nivel, temperatura y alimento. No hay una temporada nacional única de llegada.\n\n## Territorialidad, conflictos y conservación: Tagua común\n\nEntre las especies del catálogo es un buen ejemplo de territorialidad acuática: puede perseguir a congéneres, golpear con las patas y disputar nidos. Son conductas normales, no una clasificación de peligrosidad. La eliminación de vegetación palustre puede perjudicarla.\n\n## Datos curiosos y adaptaciones: Tagua común\n\nPara despegar puede correr sobre la superficie batiendo las alas; sus dedos lobulados ayudan a impulsarse al nadar.\n\n## Presencia en Angostura y alcance\n\nEl catálogo ObreVision asigna a tagua común la etiqueta «comun». Es una etiqueta interna, no una frecuencia calculada mediante censos ni prueba de presencia actual. La identificación, reproducción y estacionalidad en el embalse necesitan registros locales.\n\n## Categoría de conservación de referencia\n\nEl catálogo registra Preocupación Menor (LC). Esta etiqueta no distingue por sí sola evaluación global UICN de clasificación nacional RCE. Consultar la fuente oficial correspondiente antes de afirmar una categoría legal vigente.\n','Catálogo ObreVision; síntesis educativa; https://www.redobservadores.cl/aves/tagua-comun/','md','semilla','semilla:especie:3:ficha_ampliada',NULL,1,1,'4f7cbe975f328b2aa3deec7f01a5f8e80ffa2b4186f81b095f7e4fe0e48d153a',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(4,'especie',4,'Pato rana — ficha ampliada','# Pato rana — ficha ampliada\n\n## Identidad taxonómica\n\nPato rana (Oxyura ferruginea), familia Anatidae. Especie del catálogo de ObreVision, ID 4.\n\n## Identificación y diferencias: Pato rana\n\nPato rana de pico ancho o pato andino. Pato compacto con cola rígida que a menudo mantiene levantada. El macho reproductor puede mostrar cuerpo castaño, cabeza oscura y pico celeste; hembras y juveniles son pardos. No confundir con el pato rana de pico delgado (Oxyura vittata).\n\n## Distribución en Chile y hábitat: Pato rana\n\nHabita humedales andinos y del sur de Sudamérica. En Chile usa lagunas, lagos y tranques con aguas abiertas y vegetación de borde, también en altura. Su nombre histórico puede aparecer como Oxyura jamaicensis ferruginea.\n\n## Alimentación y función ecológica: Pato rana\n\nBucea para capturar larvas de insectos, crustáceos y otros invertebrados; también ingiere material vegetal. Sus patas posteriores favorecen la propulsión bajo el agua, pero hacen menos cómoda la marcha en tierra.\n\n## Comportamiento, actividad y reproducción: Pato rana\n\nPasa gran parte del tiempo en el agua. Durante la reproducción los machos pueden exhibir el pico, inflar el cuello y realizar movimientos de cortejo. El nido suele ocultarse en vegetación próxima al agua.\n\n## Migración y época de observación: Pato rana\n\nResidente o de movimientos regionales y altitudinales según la población. Los cambios de agua pueden favorecer desplazamientos. No es un visitante boreal ni existe un mes universal de retorno.\n\n## Territorialidad, conflictos y conservación: Pato rana\n\nPuede defender espacio y pareja frente a otros machos. La degradación de humedales y la alteración de plantas de borde reducen sitios de cría y refugio.\n\n## Datos curiosos y adaptaciones: Pato rana\n\nEl pico azul intenso del macho es más visible en época reproductiva; una hembra o un macho fuera de esa etapa pueden parecer muy distintos. Su cola rígida es una pista útil.\n\n## Presencia en Angostura y alcance\n\nEl catálogo ObreVision asigna a pato rana la etiqueta «frecuente». Es una etiqueta interna, no una frecuencia calculada mediante censos ni prueba de presencia actual. La identificación, reproducción y estacionalidad en el embalse necesitan registros locales.\n\n## Categoría de conservación de referencia\n\nEl catálogo registra Preocupación Menor (LC). Esta etiqueta no distingue por sí sola evaluación global UICN de clasificación nacional RCE. Consultar la fuente oficial correspondiente antes de afirmar una categoría legal vigente.\n','Catálogo ObreVision; síntesis educativa; https://guardiandelafauna.cl/especies/pato-rana-de-pico-ancho','md','semilla','semilla:especie:4:ficha_ampliada',NULL,1,1,'63444228b4b0739c78a48e9245f151bb01551ef9c0b74df576681e2454bc73e9',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(5,'especie',5,'Pato cuchara — ficha ampliada','# Pato cuchara — ficha ampliada\n\n## Identidad taxonómica\n\nPato cuchara (Spatula platalea), familia Anatidae. Especie del catálogo de ObreVision, ID 5.\n\n## Identificación y diferencias: Pato cuchara\n\nPico largo, ensanchado hacia el extremo, como una espátula. El macho adulto suele mostrar tonos castaños y moteado oscuro; la hembra es más parda. El pico permite separarlo del pato jergón y del pato rana incluso cuando los colores son poco visibles. Antes se denominaba Anas platalea.\n\n## Distribución en Chile y hábitat: Pato cuchara\n\nEs sudamericano, presente desde zonas subtropicales hasta Tierra del Fuego. En Chile se encuentra principalmente desde el norte chico hacia el sur, en lagunas someras, embalses y humedales ricos en vegetación.\n\n## Alimentación y función ecológica: Pato cuchara\n\nFiltra agua y barro superficial con las laminillas del pico para obtener pequeños crustáceos, insectos, semillas y otros organismos. Puede nadar barriendo la superficie con movimientos laterales del pico.\n\n## Comportamiento, actividad y reproducción: Pato cuchara\n\nForma parejas durante la reproducción y grupos fuera de ella. Anida en el suelo oculto por hierbas cerca de cuerpos de agua. En Chile se han documentado actividades reproductivas entre agosto y febrero, con variación geográfica.\n\n## Migración y época de observación: Pato cuchara\n\nPresenta residencia y desplazamientos estacionales, especialmente en poblaciones australes que buscan ambientes menos fríos. Puede concentrarse en lagunas favorables en invierno. No debe asignarse una fecha exacta de visita al embalse sin registros.\n\n## Territorialidad, conflictos y conservación: Pato cuchara\n\nLa competencia entre patos por recursos es habitual. Su dieta depende de aguas someras productivas; la desecación, contaminación y perturbación de las orillas reducen su hábitat.\n\n## Datos curiosos y adaptaciones: Pato cuchara\n\nSu pico funciona como un colador biológico: el agua sale por las laminillas mientras retiene partículas comestibles.\n\n## Presencia en Angostura y alcance\n\nEl catálogo ObreVision asigna a pato cuchara la etiqueta «frecuente». Es una etiqueta interna, no una frecuencia calculada mediante censos ni prueba de presencia actual. La identificación, reproducción y estacionalidad en el embalse necesitan registros locales.\n\n## Categoría de conservación de referencia\n\nEl catálogo registra Preocupación Menor (LC). Esta etiqueta no distingue por sí sola evaluación global UICN de clasificación nacional RCE. Consultar la fuente oficial correspondiente antes de afirmar una categoría legal vigente.\n','Catálogo ObreVision; síntesis educativa; https://www.redobservadores.cl/aves/pato-cuchara/','md','semilla','semilla:especie:5:ficha_ampliada',NULL,1,1,'0977ff73025034cb1e0cc9bb0c6d35e5f05cf195525bcca40dbf1270bda0cc5d',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(6,'especie',6,'Pato anteojillo — ficha ampliada','# Pato anteojillo — ficha ampliada\n\n## Identidad taxonómica\n\nPato anteojillo (Speculanas specularis), familia Anatidae. Especie del catálogo de ObreVision, ID 6.\n\n## Identificación y diferencias: Pato anteojillo\n\nTambién llamado pato de anteojos. Tiene una mancha blanca conspicua delante de cada ojo, plumaje pardo grisáceo y un espejo alar que puede verse mejor en vuelo. Ambos sexos se parecen. En fuentes antiguas aparece como Anas specularis.\n\n## Distribución en Chile y hábitat: Pato anteojillo\n\nPropio del sur de Chile y Argentina. Frecuenta ríos de aguas relativamente claras, lagos, lagunas y sectores con bosque ribereño. En comparación con el jergón grande es de distribución más restringida y suele encontrarse en parejas o grupos pequeños.\n\n## Alimentación y función ecológica: Pato anteojillo\n\nConsume material vegetal acuático e invertebrados; busca alimento en la superficie y orillas. Puede aprovechar zonas tranquilas de ríos y lagos.\n\n## Comportamiento, actividad y reproducción: Pato anteojillo\n\nNidifica en el suelo, a menudo en islotes o márgenes con cobertura vegetal. Los nidos son difíciles de detectar; la observación debe hacerse sin acercarse ni remover vegetación. Los adultos pueden cuidar a los polluelos.\n\n## Migración y época de observación: Pato anteojillo\n\nAlgunos individuos permanecen en su área de cría todo el año; otros se dispersan hacia el norte y el este después de reproducirse. Su menor frecuencia no significa que llegue solamente cada varios años.\n\n## Territorialidad, conflictos y conservación: Pato anteojillo\n\nEs Casi Amenazado (NT) en las evaluaciones de referencia. La alteración de ríos, perturbación humana y depredadores introducidos como el visón pueden afectarlo. Es discreto y no destaca por conflictos con personas.\n\n## Datos curiosos y adaptaciones: Pato anteojillo\n\nLas manchas faciales recuerdan unos anteojos. Su presencia hace especialmente interesante conservar los cursos de agua rodeados de vegetación nativa.\n\n## Presencia en Angostura y alcance\n\nEl catálogo ObreVision asigna a pato anteojillo la etiqueta «ocasional». Es una etiqueta interna, no una frecuencia calculada mediante censos ni prueba de presencia actual. La identificación, reproducción y estacionalidad en el embalse necesitan registros locales.\n\n## Categoría de conservación de referencia\n\nEl catálogo registra Casi Amenazado (NT). Esta etiqueta no distingue por sí sola evaluación global UICN de clasificación nacional RCE. Consultar la fuente oficial correspondiente antes de afirmar una categoría legal vigente.\n','Catálogo ObreVision; síntesis educativa; https://www.redobservadores.cl/aves/pato-anteojillo/','md','semilla','semilla:especie:6:ficha_ampliada',NULL,1,1,'fb24528cf9c945bf842c75496f037a18609b2ab519f4cc39b806df539eb66a3b',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(7,'especie',7,'Huala — ficha ampliada','# Huala — ficha ampliada\n\n## Identidad taxonómica\n\nHuala (Podiceps major), familia Podicipedidae. Especie del catálogo de ObreVision, ID 7.\n\n## Identificación y diferencias: Huala\n\nZambullidor grande, de cuello alargado, cabeza oscura con copete y pico recto puntiagudo. El cuello suele verse rojizo en plumaje reproductivo. A diferencia de un pato, tiene silueta esbelta y no presenta pico aplanado.\n\n## Distribución en Chile y hábitat: Huala\n\nDistribuido por el sur de Sudamérica. En Chile ocupa lagos, estuarios, embalses y desembocaduras con aguas abiertas, también algunos sectores costeros. Necesita profundidad suficiente para bucear y vegetación donde instalar el nido.\n\n## Alimentación y función ecológica: Huala\n\nCaptura peces y otros animales acuáticos mediante inmersiones. Puede permanecer bajo el agua y aparecer lejos del punto donde se sumergió. No debe confundirse una desaparición temporal de cámara con abandono del lugar.\n\n## Comportamiento, actividad y reproducción: Huala\n\nConstruye nidos flotantes de material vegetal sujetos a vegetación. Los adultos pueden transportar crías en el lomo. Durante la reproducción emite llamados llamativos, parecidos a lamentos, y realiza exhibiciones de pareja.\n\n## Migración y época de observación: Huala\n\nPuede permanecer todo el año en aguas interiores, aunque fuera de la reproducción algunas aves se desplazan hacia costas u otros cuerpos de agua. No realiza obligatoriamente un viaje intercontinental.\n\n## Territorialidad, conflictos y conservación: Huala\n\nDefiende espacios próximos al nido. El oleaje, cambios bruscos de nivel, pérdida de plantas, contaminación y enredos en artes de pesca pueden afectar su reproducción o supervivencia.\n\n## Datos curiosos y adaptaciones: Huala\n\nEs un zambullidor, no un pato. Las patas muy retrasadas son excelentes para nadar pero dificultan caminar sobre tierra.\n\n## Presencia en Angostura y alcance\n\nEl catálogo ObreVision asigna a huala la etiqueta «frecuente». Es una etiqueta interna, no una frecuencia calculada mediante censos ni prueba de presencia actual. La identificación, reproducción y estacionalidad en el embalse necesitan registros locales.\n\n## Categoría de conservación de referencia\n\nEl catálogo registra Preocupación Menor (LC). Esta etiqueta no distingue por sí sola evaluación global UICN de clasificación nacional RCE. Consultar la fuente oficial correspondiente antes de afirmar una categoría legal vigente.\n','Catálogo ObreVision; síntesis educativa; https://www.redobservadores.cl/aves/huala/','md','semilla','semilla:especie:7:ficha_ampliada',NULL,1,1,'0d050e10ed70e9590746392ab20188c0dc950b7ea1543f552d5a8e2a51cb8014',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(8,'especie',8,'Blanquillo — ficha ampliada','# Blanquillo — ficha ampliada\n\n## Identidad taxonómica\n\nBlanquillo (Podiceps occipitalis), familia Podicipedidae. Especie del catálogo de ObreVision, ID 8.\n\n## Identificación y diferencias: Blanquillo\n\nZambullidor menor que la huala, de tonos grisáceos y blancos, ojos rojizos y penachos claros o dorados que se aprecian mejor en reproducción. El pico es fino. Algunas clasificaciones separan el taxón altoandino juninensis del blanquillo austral.\n\n## Distribución en Chile y hábitat: Blanquillo\n\nEl blanquillo austral vive principalmente en lagunas y lagos del centro y sur de Sudamérica; puede usar costas en invierno. En Chile el nombre blanquillo se ha empleado también para poblaciones altoandinas, por lo que debe precisarse la taxonomía antes de generalizar.\n\n## Alimentación y función ecológica: Blanquillo\n\nSe alimenta sobre todo de pequeños invertebrados acuáticos, insectos y crustáceos. Bucea y picotea cerca de vegetación sumergida. Puede buscar alimento en grupo.\n\n## Comportamiento, actividad y reproducción: Blanquillo\n\nSuele agruparse y puede nidificar en colonias o cerca de otros individuos, con plataformas flotantes de vegetación. Los jóvenes de zambullidor presentan plumaje distinto al adulto y pueden viajar en el lomo de los padres.\n\n## Migración y época de observación: Blanquillo\n\nLas poblaciones australes pueden desplazarse hacia el norte en invierno, mientras otras permanecen en aguas adecuadas. Los movimientos cambian con el clima y la disponibilidad de alimento; no hay una fecha única de llegada.\n\n## Territorialidad, conflictos y conservación: Blanquillo\n\nPuede competir por sitios de nidificación, pero no es especialmente conflictivo con visitantes. La alteración de lagunas, sequías, contaminación y perturbaciones de nidos son factores de riesgo.\n\n## Datos curiosos y adaptaciones: Blanquillo\n\nLos penachos de la región de los oídos son plumas ornamentales, no orejas externas. Su cuerpo compacto y capacidad de buceo ayudan a reconocerlo.\n\n## Presencia en Angostura y alcance\n\nEl catálogo ObreVision asigna a blanquillo la etiqueta «frecuente». Es una etiqueta interna, no una frecuencia calculada mediante censos ni prueba de presencia actual. La identificación, reproducción y estacionalidad en el embalse necesitan registros locales.\n\n## Categoría de conservación de referencia\n\nEl catálogo registra Preocupación Menor (LC). Esta etiqueta no distingue por sí sola evaluación global UICN de clasificación nacional RCE. Consultar la fuente oficial correspondiente antes de afirmar una categoría legal vigente.\n','Catálogo ObreVision; síntesis educativa; https://www.redobservadores.cl/aves/blanquillo/','md','semilla','semilla:especie:8:ficha_ampliada',NULL,1,1,'5aea9bef20c7925a12e0199393d0faa4c658424cc5a76a4ba0b563eec32c54f9',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(9,'especie',9,'Playero de Baird — ficha ampliada','# Playero de Baird — ficha ampliada\n\n## Identidad taxonómica\n\nPlayero de Baird (Calidris bairdii), familia Scolopacidae. Especie del catálogo de ObreVision, ID 9.\n\n## Identificación y diferencias: Playero de Baird\n\nPequeña ave playera, de dorso pardo escamado, vientre claro, patas oscuras y pico negro relativamente fino. Tiene alas largas cuyas puntas suelen sobrepasar la cola cuando descansa. No es un pato pequeño ni debe confundirse automáticamente con todos los otros playeros.\n\n## Distribución en Chile y hábitat: Playero de Baird\n\nCría en regiones árticas de Norteamérica. Pasa la estación no reproductiva en Sudamérica, incluido gran parte de Chile, donde utiliza costas, bordes de lagunas, vegas, humedales altoandinos y orillas interiores.\n\n## Alimentación y función ecológica: Playero de Baird\n\nBusca insectos, larvas y otros pequeños invertebrados picoteando superficies de barro, arena o vegetación baja. Las orillas descubiertas son fundamentales para recuperar energía después de sus vuelos.\n\n## Comportamiento, actividad y reproducción: Playero de Baird\n\nDurante la cría utiliza ambientes de tundra. En Chile suele observarse fuera de reproducción; puede formar grupos propios o compartir áreas de alimentación con otras aves playeras. Su plumaje varía a lo largo del ciclo anual.\n\n## Migración y época de observación: Playero de Baird\n\nMigrante boreal de larga distancia: llega al hemisferio sur durante primavera austral, con presencia típica entre septiembre y abril, especialmente en verano. Algunos ejemplares permanecen fuera de esa ventana. Regresa al norte para reproducirse. Las fechas son orientativas, no un pronóstico para Angostura.\n\n## Territorialidad, conflictos y conservación: Playero de Baird\n\nEs sensible a perturbaciones repetidas durante alimentación y descanso. La pérdida de humedales en distintos países afecta su ruta completa. Evita hacerlo volar para tomar fotografías.\n\n## Datos curiosos y adaptaciones: Playero de Baird\n\nPuede viajar miles de kilómetros entre tundras árticas y humedales sudamericanos. Sus largas alas son una adaptación útil para desplazamientos extensos.\n\n## Presencia en Angostura y alcance\n\nEl catálogo ObreVision asigna a playero de baird la etiqueta «frecuente». Es una etiqueta interna, no una frecuencia calculada mediante censos ni prueba de presencia actual. La identificación, reproducción y estacionalidad en el embalse necesitan registros locales.\n\n## Categoría de conservación de referencia\n\nEl catálogo registra Preocupación Menor (LC). Esta etiqueta no distingue por sí sola evaluación global UICN de clasificación nacional RCE. Consultar la fuente oficial correspondiente antes de afirmar una categoría legal vigente.\n','Catálogo ObreVision; síntesis educativa; https://www.redobservadores.cl/aves/playero-de-baird/','md','semilla','semilla:especie:9:ficha_ampliada',NULL,1,1,'52f431e04080dd12f5e1a349ba1d41e1920670d70a6c0baecd84a1cf0dfa66ed',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(10,'especie',10,'Becacina — ficha ampliada','# Becacina — ficha ampliada\n\n## Identidad taxonómica\n\nBecacina (Gallinago magellanica), familia Scolopacidae. Especie del catálogo de ObreVision, ID 10.\n\n## Identificación y diferencias: Becacina\n\nPico recto muy largo, patas relativamente cortas y plumaje pardo rayado que se confunde con hierbas y barro. La becacina común ha sido tratada históricamente como Gallinago paraguaiae magellanica; no es la becacina grande ni la de la puna.\n\n## Distribución en Chile y hábitat: Becacina\n\nHabita humedales y praderas encharcadas del sur de Sudamérica. En Chile utiliza vegas, pastizales húmedos, bordes con juncos y suelos blandos. Suele pasar inadvertida donde hay cobertura densa.\n\n## Alimentación y función ecológica: Becacina\n\nIntroduce el pico sensible en suelos húmedos para localizar lombrices, larvas y otros invertebrados. Su alimento puede estar oculto bajo la superficie.\n\n## Comportamiento, actividad y reproducción: Becacina\n\nEs esquiva; cuando se asusta puede levantar vuelo repentinamente y escapar con maniobras rápidas. Anida en el suelo con cobertura. El cortejo puede incluir vuelos de exhibición y sonidos producidos por las plumas de la cola.\n\n## Migración y época de observación: Becacina\n\nParte de las aves australes se desplaza hacia latitudes más septentrionales en otoño e invierno. Se ha descrito llegada a Patagonia hacia fines de agosto para nidificar. Otras poblaciones pueden permanecer en zonas adecuadas durante el año.\n\n## Territorialidad, conflictos y conservación: Becacina\n\nEs más propensa a huir que a confrontar personas. El drenaje de vegas, pisoteo de nidos, perros y alteraciones del suelo húmedo pueden afectarla.\n\n## Datos curiosos y adaptaciones: Becacina\n\nSu camuflaje es tan eficaz que puede resultar difícil encontrarla aun cuando esté cerca. El sonido del cortejo no siempre proviene de la garganta.\n\n## Presencia en Angostura y alcance\n\nEl catálogo ObreVision asigna a becacina la etiqueta «comun». Es una etiqueta interna, no una frecuencia calculada mediante censos ni prueba de presencia actual. La identificación, reproducción y estacionalidad en el embalse necesitan registros locales.\n\n## Categoría de conservación de referencia\n\nEl catálogo registra Preocupación Menor (LC). Esta etiqueta no distingue por sí sola evaluación global UICN de clasificación nacional RCE. Consultar la fuente oficial correspondiente antes de afirmar una categoría legal vigente.\n','Catálogo ObreVision; síntesis educativa; https://simbio.mma.gob.cl/Especies/Details/4887','md','semilla','semilla:especie:10:ficha_ampliada',NULL,1,1,'ed4a08a190a694687f6bd856f45d5f7d919011978c181307f4957eae9e179903',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(11,'especie',11,'Garza grande — ficha ampliada','# Garza grande — ficha ampliada\n\n## Identidad taxonómica\n\nGarza grande (Ardea alba), familia Ardeidae. Especie del catálogo de ObreVision, ID 11.\n\n## Identificación y diferencias: Garza grande\n\nGarza blanca grande, de cuello y patas largos, pico normalmente amarillo fuera de la reproducción y patas negras. Al volar recoge el cuello formando una curva. La garza chica suele tener pico negro y pies amarillos; la garza cuca es una especie diferente y puede ser mayor.\n\n## Distribución en Chile y hábitat: Garza grande\n\nTiene distribución muy extensa en el mundo. En Chile frecuenta estuarios, lagunas, ríos, pantanos y canales, desde el norte hasta el sur. Utiliza aguas poco profundas donde puede caminar y detectar presas.\n\n## Alimentación y función ecológica: Garza grande\n\nCaza peces, anfibios, insectos y crustáceos, además de otras presas pequeñas oportunistas. Suele permanecer inmóvil antes de lanzar un golpe rápido con el pico.\n\n## Comportamiento, actividad y reproducción: Garza grande\n\nPuede alimentarse sola y dormir o reproducirse en colonias, incluso con otras garzas. Construye nidos de ramas sobre árboles o vegetación adecuada. Durante la reproducción pueden aparecer plumas ornamentales.\n\n## Migración y época de observación: Garza grande\n\nResidente en muchas zonas de Chile, con desplazamientos locales o estacionales según agua y alimento. No todas las poblaciones del mundo tienen el mismo patrón migratorio.\n\n## Territorialidad, conflictos y conservación: Garza grande\n\nPuede defender un punto de pesca frente a otras aves. Su pico es una herramienta de caza y defensa; no se debe manipular una garza herida. Pierde hábitat cuando se degradan aguas someras y colonias de nidificación.\n\n## Datos curiosos y adaptaciones: Garza grande\n\nAunque parece inmóvil durante mucho tiempo, puede atacar una presa en un movimiento muy rápido. En vuelo su cuello recogido la distingue de aves que vuelan con el cuello extendido.\n\n## Presencia en Angostura y alcance\n\nEl catálogo ObreVision asigna a garza grande la etiqueta «comun». Es una etiqueta interna, no una frecuencia calculada mediante censos ni prueba de presencia actual. La identificación, reproducción y estacionalidad en el embalse necesitan registros locales.\n\n## Categoría de conservación de referencia\n\nEl catálogo registra Preocupación Menor (LC). Esta etiqueta no distingue por sí sola evaluación global UICN de clasificación nacional RCE. Consultar la fuente oficial correspondiente antes de afirmar una categoría legal vigente.\n','Catálogo ObreVision; síntesis educativa; https://avesnativaschilenas.cl/especie/garza-grande/','md','semilla','semilla:especie:11:ficha_ampliada',NULL,1,1,'f5fb7d73ae789e3a12334772ce098e3709c32038a631688c8222d5c3533945ce',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(12,'especie',12,'Huairavo — ficha ampliada','# Huairavo — ficha ampliada\n\n## Identidad taxonómica\n\nHuairavo (Nycticorax nycticorax), familia Ardeidae. Especie del catálogo de ObreVision, ID 12.\n\n## Identificación y diferencias: Huairavo\n\nGarza de cuerpo robusto, cuello corto en reposo, corona y dorso oscuros, alas grises y ojos rojos en adultos. Los juveniles son pardos moteados y pueden confundirse con otras garzas. También se llama garza bruja o martinete.\n\n## Distribución en Chile y hábitat: Huairavo\n\nPosee una distribución mundial extensa. En Chile habita riberas, esteros, lagunas, humedales costeros y sectores arbolados próximos al agua. Durante el día puede descansar oculto en ramas.\n\n## Alimentación y función ecológica: Huairavo\n\nConsume peces, anfibios, crustáceos, insectos y otras presas pequeñas. Caza al acecho en orillas y aguas someras, particularmente al atardecer y durante la noche, aunque también puede hacerlo de día.\n\n## Comportamiento, actividad y reproducción: Huairavo\n\nPuede nidificar en colonias sobre árboles o vegetación alta. Emite llamadas ásperas, especialmente en vuelo. Los juveniles no presentan todavía los mismos ojos rojos y contraste de plumaje que los adultos.\n\n## Migración y época de observación: Huairavo\n\nMuchas poblaciones chilenas son residentes con desplazamientos locales. La actividad nocturna disminuye la probabilidad de detección diurna, pero no significa que el ave haya migrado.\n\n## Territorialidad, conflictos y conservación: Huairavo\n\nPuede defender su lugar de descanso o nido, y las colonias pueden ser ruidosas. No acercarse a nidos ni utilizar luces intensas para observarlo de noche. La pérdida de árboles ribereños y aguas de buena calidad lo afecta.\n\n## Datos curiosos y adaptaciones: Huairavo\n\nEl nombre científico Nycticorax alude a su actividad nocturna; su apariencia encogida cambia notablemente cuando estira el cuello para pescar.\n\n## Presencia en Angostura y alcance\n\nEl catálogo ObreVision asigna a huairavo la etiqueta «frecuente». Es una etiqueta interna, no una frecuencia calculada mediante censos ni prueba de presencia actual. La identificación, reproducción y estacionalidad en el embalse necesitan registros locales.\n\n## Categoría de conservación de referencia\n\nEl catálogo registra Preocupación Menor (LC). Esta etiqueta no distingue por sí sola evaluación global UICN de clasificación nacional RCE. Consultar la fuente oficial correspondiente antes de afirmar una categoría legal vigente.\n','Catálogo ObreVision; síntesis educativa; https://www.mhnconcepcion.gob.cl/galeria/aves-nativas','md','semilla','semilla:especie:12:ficha_ampliada',NULL,1,1,'143da9d991b84530d4cba0ed888d3a30365f21b8a27fe6184db070d22c3614a4',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(13,'especie',13,'Lechuza blanca — ficha ampliada','# Lechuza blanca — ficha ampliada\n\n## Identidad taxonómica\n\nLechuza blanca (Tyto furcata), familia Tytonidae. Especie del catálogo de ObreVision, ID 13.\n\n## Identificación y diferencias: Lechuza blanca\n\nLechuza americana o blanca. Disco facial en forma de corazón, ojos oscuros, vientre claro y dorso beige grisáceo. El catálogo usa Tyto alba, nombre histórico de un complejo que muchas clasificaciones separan como Tyto furcata en América. No es un búho con penachos.\n\n## Distribución en Chile y hábitat: Lechuza blanca\n\nEn Chile posee una distribución amplia, particularmente en ambientes abiertos de la zona centro-sur: praderas, campos, construcciones rurales y bordes de bosque. No es un ave acuática; puede cazar cerca de humedales.\n\n## Alimentación y función ecológica: Lechuza blanca\n\nSe alimenta principalmente de pequeños mamíferos, incluidos roedores. Localiza presas por el oído y la vista, y traga presas pequeñas enteras. Expulsa egagrópilas que contienen pelos y huesos no digeridos.\n\n## Comportamiento, actividad y reproducción: Lechuza blanca\n\nEs nocturna o crepuscular. Nidifica en cavidades, árboles huecos o estructuras adecuadas, sin elaborar un nido complejo. Los adultos aprovisionan a las crías durante semanas. Su vocalización puede ser un chillido áspero, no el ulular típico imaginado.\n\n## Migración y época de observación: Lechuza blanca\n\nPrincipalmente residente, con dispersión de jóvenes en busca de territorios. Puede pasar inadvertida durante el día; no observarla no demuestra ausencia. No tiene una temporada fija de llegada desde otro continente.\n\n## Territorialidad, conflictos y conservación: Lechuza blanca\n\nEs depredadora natural de roedores y presta un servicio ecológico. Rodenticidas, choques con vehículos, pérdida de refugios y persecución por supersticiones son riesgos. No debe capturarse ni utilizarse como mascota.\n\n## Datos curiosos y adaptaciones: Lechuza blanca\n\nEl disco facial dirige sonidos hacia sus oídos; las plumas de vuelo reducen ruido. Las egagrópilas permiten estudiar su dieta sin capturar al ave.\n\n## Presencia en Angostura y alcance\n\nEl catálogo ObreVision asigna a lechuza blanca la etiqueta «frecuente». Es una etiqueta interna, no una frecuencia calculada mediante censos ni prueba de presencia actual. La identificación, reproducción y estacionalidad en el embalse necesitan registros locales.\n\n## Categoría de conservación de referencia\n\nEl catálogo registra Preocupación Menor (LC). Esta etiqueta no distingue por sí sola evaluación global UICN de clasificación nacional RCE. Consultar la fuente oficial correspondiente antes de afirmar una categoría legal vigente.\n','Catálogo ObreVision; síntesis educativa; https://www.redobservadores.cl/aves/lechuza/','md','semilla','semilla:especie:13:ficha_ampliada',NULL,1,1,'4f01946dcc94867261e78ff8cae1367cd17aa1ca1886339a04b805d3248a8ecc',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(14,'especie',14,'Hued hued del sur — ficha ampliada','# Hued hued del sur — ficha ampliada\n\n## Identidad taxonómica\n\nHued hued del sur (Pteroptochos tarnii), familia Rhinocryptidae. Especie del catálogo de ObreVision, ID 14.\n\n## Identificación y diferencias: Hued hued del sur\n\nAve terrestre robusta, de plumaje oscuro con tonos castaños, garganta negruzca y patas fuertes. Su cola puede mantenerse levantada. El hued-hued castaño (Pteroptochos castaneus) es otra especie; tampoco es un chucao.\n\n## Distribución en Chile y hábitat: Hued hued del sur\n\nHabita bosques templados del sur de Chile desde el entorno del río Biobío hacia el sur, y sectores boscosos vecinos de Argentina. Prefiere sotobosque denso, quebradas, hojarasca y vegetación húmeda. No necesita vivir sobre el agua del embalse.\n\n## Alimentación y función ecológica: Hued hued del sur\n\nBusca invertebrados en la hojarasca y el suelo, removiendo hojas con las patas y el pico. Consume insectos y otros animales pequeños del bosque.\n\n## Comportamiento, actividad y reproducción: Hued hued del sur\n\nEs territorial, reservado y se mueve principalmente por el suelo o entre ramas bajas. Se detecta a menudo por sus llamados potentes. Puede usar cavidades o sitios protegidos para nidificar.\n\n## Migración y época de observación: Hued hued del sur\n\nGeneralmente residente del bosque, con desplazamientos locales. La detección cambia con actividad vocal y cobertura vegetal. No es un migrante boreal ni tiene un calendario anual de visita a lagunas.\n\n## Territorialidad, conflictos y conservación: Hued hued del sur\n\nDefiende su territorio mediante vocalizaciones. Su vuelo limitado a trayectos cortos hace relevante la conectividad de fragmentos de bosque. La pérdida de sotobosque y la fragmentación son amenazas.\n\n## Datos curiosos y adaptaciones: Hued hued del sur\n\nEs más fácil escucharlo que verlo: el nombre hued-hued imita parte de su vocalización. Pertenece a los tapaculos, aves especializadas en moverse por vegetación densa.\n\n## Presencia en Angostura y alcance\n\nEl catálogo ObreVision asigna a hued hued del sur la etiqueta «frecuente». Es una etiqueta interna, no una frecuencia calculada mediante censos ni prueba de presencia actual. La identificación, reproducción y estacionalidad en el embalse necesitan registros locales.\n\n## Categoría de conservación de referencia\n\nEl catálogo registra Preocupación Menor (LC). Esta etiqueta no distingue por sí sola evaluación global UICN de clasificación nacional RCE. Consultar la fuente oficial correspondiente antes de afirmar una categoría legal vigente.\n','Catálogo ObreVision; síntesis educativa; https://simbio.mma.gob.cl/Especies/Details/5014','md','semilla','semilla:especie:14:ficha_ampliada',NULL,1,1,'f028b2246fa48c26a4c3f4226ef73875b695481f66885ed4b47c3780f59e0a52',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(15,'especie',15,'Flamenco chileno — ficha ampliada','# Flamenco chileno — ficha ampliada\n\n## Identidad taxonómica\n\nFlamenco chileno (Phoenicopterus chilensis), familia Phoenicopteridae. Especie del catálogo de ObreVision, ID 15.\n\n## Identificación y diferencias: Flamenco chileno\n\nAve alta, de cuello y patas largos, plumaje rosado pálido, pico curvado con amplia zona negra y patas grisáceas con articulaciones y pies rosados. En vuelo se ven plumas negras en las alas. Los jóvenes suelen ser grisáceos.\n\n## Distribución en Chile y hábitat: Flamenco chileno\n\nEs sudamericano. En Chile utiliza salares y lagunas altoandinas, humedales costeros y ambientes australes. Comparte parte de su rango con flamencos andino y de James, pero no son la misma especie.\n\n## Alimentación y función ecológica: Flamenco chileno\n\nFiltra pequeñas algas, microorganismos e invertebrados con el pico invertido en agua somera. El pigmento rosado procede de carotenoides presentes en la dieta, no de un colorante producido de la nada.\n\n## Comportamiento, actividad y reproducción: Flamenco chileno\n\nEs muy social y forma grupos que pueden realizar exhibiciones coordinadas. Nidifica en colonias y construye montículos de barro; las crías pueden agruparse en guarderías. La reproducción depende de las condiciones del humedal.\n\n## Migración y época de observación: Flamenco chileno\n\nRealiza desplazamientos regionales, altitudinales y transfronterizos según clima y agua. En humedales costeros de Chile central puede observarse sobre todo de otoño a primavera; en zonas australes aumentan concentraciones invernales en algunos sitios. No es raro en todo Chile ni tiene un calendario fijo para Angostura.\n\n## Territorialidad, conflictos y conservación: Flamenco chileno\n\nCasi Amenazado (NT) en fuentes de referencia. Puede ser sensible a molestias de colonias y a cambios en la disponibilidad de agua, especialmente en salares. La observación debe hacerse a distancia.\n\n## Datos curiosos y adaptaciones: Flamenco chileno\n\nSe alimenta con la cabeza hacia abajo gracias al diseño de su pico. Su color rosado aumenta con la incorporación de pigmentos de la dieta; los polluelos no nacen rosados intensos.\n\n## Presencia en Angostura y alcance\n\nEl catálogo ObreVision asigna a flamenco chileno la etiqueta «ocasional». Es una etiqueta interna, no una frecuencia calculada mediante censos ni prueba de presencia actual. La identificación, reproducción y estacionalidad en el embalse necesitan registros locales.\n\n## Categoría de conservación de referencia\n\nEl catálogo registra Casi Amenazado (NT). Esta etiqueta no distingue por sí sola evaluación global UICN de clasificación nacional RCE. Consultar la fuente oficial correspondiente antes de afirmar una categoría legal vigente.\n','Catálogo ObreVision; síntesis educativa; https://fcmarina.cl/programas/flamenco-chileno','md','semilla','semilla:especie:15:ficha_ampliada',NULL,1,1,'07b4b092c6af38eee9d02b97b9e1498616a6850ac38258a1e264227a1ba7d6a1',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(16,'especie',16,'Gaviota de Franklin — ficha ampliada','# Gaviota de Franklin — ficha ampliada\n\n## Identidad taxonómica\n\nGaviota de Franklin (Leucophaeus pipixcan), familia Laridae. Especie del catálogo de ObreVision, ID 16.\n\n## Identificación y diferencias: Gaviota de Franklin\n\nGaviota de tamaño mediano a pequeño, alas grises y puntas negras con blanco. En reproducción presenta capucha negra y pico rojizo; fuera de reproducción la capucha queda incompleta y el pico suele oscurecerse. No confundir con gaviota cáhuil o dominicana; el patrón de alas es útil.\n\n## Distribución en Chile y hábitat: Gaviota de Franklin\n\nSe reproduce en humedales interiores de Norteamérica y pasa su periodo no reproductivo principalmente en la costa pacífica sudamericana. En Chile es habitual en numerosas playas, estuarios y bahías, particularmente durante primavera y verano. Puede visitar aguas interiores.\n\n## Alimentación y función ecológica: Gaviota de Franklin\n\nCome insectos, pequeños peces, crustáceos y otros invertebrados. Busca alimento en vuelo, sobre el agua o en el suelo. Su dieta varía entre ambientes de cría y de descanso migratorio.\n\n## Comportamiento, actividad y reproducción: Gaviota de Franklin\n\nEs gregaria y puede formar grandes bandadas. En su área de cría norteamericana anida en colonias de humedales. Las concentraciones chilenas habituales corresponden principalmente al periodo no reproductivo.\n\n## Migración y época de observación: Gaviota de Franklin\n\nMigrante boreal de larga distancia; se observa típicamente de octubre a abril en el sur de Chile, con variación regional y algunos individuos fuera de temporada. Regresa a Norteamérica para reproducirse. Su llegada anual no significa que sea rara a escala nacional.\n\n## Territorialidad, conflictos y conservación: Gaviota de Franklin\n\nPuede disputar alimento o espacio en bandadas, pero no debe confundirse con la conducta de gaviotas urbanas de otras especies. Pérdida de hábitat, contaminación y disturbio de sitios de descanso afectan su ruta. Referencia de conservación: LC en el RCE chileno.\n\n## Datos curiosos y adaptaciones: Gaviota de Franklin\n\nTiene un ciclo anual que conecta humedales de Norteamérica con costas sudamericanas. Su capucha cambia notablemente entre plumajes; una fotografía invernal puede mostrar un aspecto distinto.\n\n## Presencia en Angostura y alcance\n\nEl catálogo ObreVision asigna a gaviota de franklin la etiqueta «frecuente». Es una etiqueta interna, no una frecuencia calculada mediante censos ni prueba de presencia actual. La identificación, reproducción y estacionalidad en el embalse necesitan registros locales.\n\n## Categoría de conservación de referencia\n\nLa gaviota de Franklin fue clasificada como Preocupación Menor (LC) en el 16.º proceso RCE de Chile, según ROC.\n','Catálogo ObreVision; síntesis educativa; https://www.redobservadores.cl/proyectos/dia-de-la-gaviota/','md','semilla','semilla:especie:16:ficha_ampliada',NULL,1,1,'9c90c3dbefdd88d1fe51261ff1b5d3feb8015ef266b66d3d86b5dc183d52b16b',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(17,'especie',17,'Yeco — ficha ampliada','# Yeco — ficha ampliada\n\n## Identidad taxonómica\n\nYeco (Nannopterum brasilianum), familia Phalacrocoracidae. Especie del catálogo de ObreVision, ID 17.\n\n## Identificación y diferencias: Yeco\n\nCormorán yeco, también llamado pato yeco aunque no es un pato. Adulto de plumaje oscuro, cuello largo y pico con punta ganchuda; jóvenes pueden ser más pardos. En literatura anterior aparece como Phalacrocorax brasilianus.\n\n## Distribución en Chile y hábitat: Yeco\n\nAmpliamente distribuido en América. En Chile utiliza ríos, lagos, embalses, estuarios y costas. Descansa en ramas, rocas, postes u otras estructuras próximas al agua; puede formar colonias de nidificación en árboles.\n\n## Alimentación y función ecológica: Yeco\n\nSe alimenta principalmente de peces que persigue bajo el agua. Nada con los pies palmeados y utiliza el pico para sujetar la presa. Puede pescar solo o en grupos.\n\n## Comportamiento, actividad y reproducción: Yeco\n\nSuele posarse con alas extendidas después de bucear. Nidifica en colonias, construyendo nidos de ramas, y alimenta a sus crías. Los grupos de descanso pueden cambiar de sitio según las condiciones del lugar.\n\n## Migración y época de observación: Yeco\n\nEn Chile es principalmente residente y móvil: se desplaza entre sitios de pesca, descanso y reproducción, con variaciones regionales. No es un migrante boreal de llegada estival fija.\n\n## Territorialidad, conflictos y conservación: Yeco\n\nSu consumo de peces puede generar preocupación en criaderos o pesquerías locales; eso no prueba daño económico en Angostura ni justifica perseguirlo. El riesgo debe evaluarse con datos. Enredos en redes, contaminación y pérdida de dormideros son amenazas.\n\n## Datos curiosos y adaptaciones: Yeco\n\nExtiende las alas para favorecer el secado y puede regular su postura después de bucear. Su nombre popular pato yeco no refleja su parentesco: es un cormorán.\n\n## Presencia en Angostura y alcance\n\nEl catálogo ObreVision asigna a yeco la etiqueta «frecuente». Es una etiqueta interna, no una frecuencia calculada mediante censos ni prueba de presencia actual. La identificación, reproducción y estacionalidad en el embalse necesitan registros locales.\n\n## Categoría de conservación de referencia\n\nYeco: Preocupación Menor (LC) en evaluaciones globales de referencia. La categoría RCE nacional debe verificarse por separado.\n','Catálogo ObreVision; síntesis educativa; https://www.mhnconcepcion.gob.cl/galeria/aves-nativas','md','semilla','semilla:especie:17:ficha_ampliada',NULL,1,1,'806ae816c2260f0822df1f5f7b311f8505179c503ac5c643352b3da4a9b43aab',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(18,'general',NULL,'Migración de aves en Chile','# Migración de aves en Chile\n\n## Qué es la migración y por qué ocurre\n\nLa migración es un desplazamiento periódico entre áreas de reproducción y áreas donde el ave pasa otra parte del año. Puede responder a cambios de alimento, duración del día, temperatura, disponibilidad de agua y oportunidades de reproducción. Dispersión es el movimiento hacia otro sitio sin necesidad de un retorno estacional. Un ave residente puede desplazarse entre humedales sin convertirse en migrante boreal.\n\n## Cuáles de las 17 especies realizan los viajes más largos\n\nEl playero de Baird (Calidris bairdii) y la gaviota de Franklin (Leucophaeus pipixcan) son los dos ejemplos más claros de migración intercontinental regular del catálogo. Ambos se reproducen en Norteamérica y llegan a Sudamérica durante la estación no reproductiva. Recorren miles de kilómetros. Sin datos comparables de seguimiento individual, no se puede ordenar con precisión qué individuo vuela más lejos ni dar una distancia exacta desde Angostura.\n\n## Playero de Baird: llegada y regreso\n\nEl playero de Baird llega a Chile principalmente durante la primavera austral, con presencia típica de septiembre a abril y mayor oportunidad de verlo en verano. Se distribuye por costas, lagunas interiores y humedales altoandinos. La salida hacia Norteamérica ocurre principalmente en otoño austral. Algunos individuos pueden permanecer en Chile durante el invierno. Es frecuente en hábitats apropiados en temporada; no es un visitante accidental del país.\n\n## Gaviota de Franklin: llegada y regreso\n\nLa gaviota de Franklin aparece en numerosas costas de Chile en primavera y verano. En el sur de Chile, octubre a abril es una ventana orientativa, no una regla estricta. Se reproduce en Norteamérica y puede formar grandes bandadas en costas sudamericanas. Algunos individuos permanecen fuera de la temporada habitual. Una observación en el litoral de Biobío no demuestra presencia en el embalse de Angostura ese mismo día.\n\n## Flamenco chileno: movimientos regionales y altitudinales\n\nEl flamenco chileno puede trasladarse entre salares andinos y humedales de Sudamérica según agua, alimento y clima. En la costa de Chile central se describe presencia especialmente entre otoño y primavera; algunos humedales australes reciben concentraciones invernales. Su abundancia varía mucho entre sitios. No hay una fecha fija de llegada a Angostura y no debe describirse como raro en todos los ambientes de Chile.\n\n## Cisne de cuello negro: desplazamientos oportunistas\n\nEl cisne de cuello negro puede moverse entre lagunas y regiones, especialmente cuando cambian el nivel del agua, la vegetación y la calidad del hábitat. Algunas poblaciones presentan movimientos estacionales, mientras en río Cruces se han descrito desplazamientos irregulares. No es correcto decir que todos los cisnes se van al norte en invierno.\n\n## Pato jergón y tagua común: residencia y movilidad\n\nEl pato jergón grande y la tagua común pueden observarse a lo largo del año en humedales apropiados. La concentración de individuos cambia según reproducción, disponibilidad de agua y alimento. Algunas poblaciones de jergón se desplazan estacionalmente. La tagua también cambia de sitio. No hay un día nacional de llegada ni retorno.\n\n## Pato rana y pato cuchara: movimientos regionales\n\nEl pato rana de pico ancho presenta desplazamientos locales o altitudinales según población y condiciones del humedal. El pato cuchara puede desplazarse desde áreas australes durante los meses fríos y permanecer en otras localidades. Ninguno de los dos requiere una migración anual al Ártico. Su presencia mensual depende de la región y del ambiente.\n\n## Pato anteojillo: dispersión después de la cría\n\nEl pato anteojillo es residente en parte de su rango y también presenta dispersión hacia el norte o el este después de la reproducción. Es menos extendido que el jergón grande y está asociado a ambientes de agua y bosque. No se puede predecir una fecha anual de visita a un sitio sin registros.\n\n## Huala y blanquillo: cambios estacionales\n\nLa huala puede desplazarse hacia el litoral después de la reproducción. El blanquillo austral puede trasladarse hacia el norte durante el invierno y utilizar aguas costeras. En ambos casos existen diferencias entre poblaciones. Los zambullidores pueden estar presentes en un lugar sin que el visitante los vea por pasar tiempo bajo el agua.\n\n## Becacina: movimientos australes\n\nLa becacina común puede desplazarse desde Patagonia hacia el norte durante otoño e invierno. Se ha descrito llegada a áreas australes de reproducción hacia fines de agosto. En otras áreas hay presencia a lo largo del año. El camuflaje y la conducta reservada influyen en los registros.\n\n## Garza grande, huairavo y yeco: residentes móviles\n\nLa garza grande, el huairavo y el yeco presentan residencia en muchas localidades chilenas y movimientos relacionados con alimento, agua, sitios de descanso y reproducción. No son migrantes boreales obligados. El huairavo suele ser menos visible de día por sus hábitos crepusculares y nocturnos.\n\n## Lechuza blanca y hued-hued del sur: aves terrestres residentes\n\nLa lechuza blanca y el hued-hued del sur son principalmente residentes. Los jóvenes pueden dispersarse al buscar territorio. La lechuza se observa con mayor facilidad de noche y el hued-hued se detecta con frecuencia por su canto dentro del bosque. Una cámara dirigida al agua no es adecuada para determinar su ausencia.\n\n## Calendario general: septiembre a noviembre, primavera\n\nComienza o aumenta la presencia de migrantes boreales como el playero de Baird y la gaviota de Franklin. Muchas aves residentes también inician actividades de reproducción. El calendario cambia con latitud, altitud, clima y especie.\n\n## Calendario general: diciembre a febrero, verano\n\nEs una buena estación para observar los dos migrantes boreales del catálogo en hábitats adecuados. Aves residentes pueden estar criando. Las sequías y el descenso de agua pueden concentrar individuos en algunos sitios y reducir su presencia en otros.\n\n## Calendario general: marzo a mayo, otoño\n\nGran parte de los migrantes boreales inicia el regreso hacia el norte. Algunas aves australes se desplazan a zonas menos frías, y los flamencos pueden aparecer en humedales costeros centrales. La salida no ocurre de manera simultánea en todas las poblaciones.\n\n## Calendario general: junio a agosto, invierno\n\nContinúan presentes numerosas aves residentes y visitantes regionales. Es posible observar algunos migrantes boreales que no regresaron ese año, pero suelen ser menos frecuentes. Los humedales pueden recibir concentraciones de aves desplazadas de zonas frías o secas.\n\n## Cómo se orientan las aves durante la migración\n\nSegún la especie, pueden combinar señales del sol, estrellas, campo magnético terrestre, paisaje y experiencia. Para sostener el vuelo almacenan energía, especialmente grasa, y necesitan sitios de descanso y alimentación. No todas usan la misma ruta ni viajan en formación de V.\n\n## Qué diferencia existe entre migración y presencia en Angostura\n\nLos periodos indicados son aproximaciones para Chile, no resultados de monitoreo de la ensenada. La estación, hora, nivel del agua, esfuerzo de observación y disponibilidad de alimento modifican la detección. Sin datos locales fechados no es posible calcular cada cuánto llega una especie ni garantizar que se encuentre visible hoy.\n','ROC; Museo de Historia Natural de Valparaíso; Fundación Conservación Marina; SIMBIO; síntesis educativa','md','semilla','semilla:general:01_migraciones_chile',NULL,1,1,'3de58c712bafb0bb73ec2a90963b2c5dd11fc22aeb7a3df2e6985f0252cc2626',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(19,'general',NULL,'Aves ocasionales, poco frecuentes y visitantes en Chile','# Aves ocasionales, poco frecuentes y visitantes en Chile\n\n## Qué significa que un ave sea rara\n\nRara en un lugar no significa rara en todo Chile ni amenazada de extinción. Una especie puede ser numerosa en la costa, pero inusual en un embalse interior. La rareza debe definirse por lugar, periodo, hábitat y esfuerzo de observación. La frecuencia anual necesita listas o censos repetidos, no una impresión de una sola visita.\n\n## Flamenco chileno y pato anteojillo en el catálogo local\n\nEl catálogo interno de ObreVision etiqueta al flamenco chileno y al pato anteojillo como ocasionales en Angostura. Esta no es una estadística de avistamientos. El flamenco puede ser común localmente en determinados salares o humedales costeros, mientras el anteojillo tiene una distribución más asociada a ríos y lagos del sur con vegetación. Ninguno debe presentarse como ave que llega cada cinco o diez años sin evidencia.\n\n## Gaviota de Franklin y playero de Baird fuera de temporada\n\nLa gaviota de Franklin y el playero de Baird visitan regularmente Chile en primavera y verano. Verlos durante el invierno puede resultar menos habitual, pero ocurre en algunos sitios. No son especies accidentales a escala nacional. El playero de Baird también utiliza lagunas interiores, y la gaviota de Franklin se concentra especialmente en ambientes costeros.\n\n## Aves difíciles de observar aunque sean residentes\n\nLa becacina se oculta en vegetación y barro. El huairavo y la lechuza blanca son más activos con poca luz. El hued-hued del sur vive en sotobosque. La falta de registros visuales de estas aves puede deberse a la hora, ubicación de cámaras o comportamiento, no necesariamente a baja abundancia.\n\n## Visitantes accidentales: qué es un ave errante\n\nUn ave errante aparece fuera de su distribución habitual, por dispersión, viento, desvío migratorio u otras circunstancias. Puede documentarse una vez y no volver a verse durante años. No tiene por definición un calendario predecible de regreso. Una nueva detección requiere evidencia fotográfica, sonora o descripción detallada validada por especialistas.\n\n## Ejemplo fuera del catálogo: chorlo de pico grueso\n\nEl chorlo de pico grueso (Charadrius wilsonia, actualmente también tratado como Anarhynchus wilsonia) es una rareza documentada en Chile. Un artículo del Boletín del Museo Nacional de Historia Natural registró un ejemplar en diciembre de 2008 cerca de la desembocadura del río Loa, Región de Antofagasta. Esa fecha es un registro histórico, no una temporada anual de visita. Fuente: https://boletinmnhn.cl/index.php/ojs/article/view/237\n\n## Ejemplos de registros poco habituales en islas oceánicas\n\nUn trabajo publicado en 2010 sobre las aves de Rapa Nui documentó registros locales poco habituales, entre ellos el petrel de Murphy (Pterodroma ultima) y el ave del trópico de cola blanca (Phaethon lepturus). Son ejemplos de registros insulares, no evidencia de que estas especies lleguen al embalse ni de que sean raras en toda su distribución mundial. El año corresponde a la publicación; no se asigna un mes de visita sin revisar la observación original.\n\n## Otras aves migratorias regulares de Chile\n\nFuera de las 17 especies de ObreVision, el zarapito de pico recto (Limosa haemastica), los pitotoys (Tringa spp.) y el playero blanco (Calidris alba) son ejemplos de visitantes boreales. El fío-fío y el run-run presentan migraciones sudamericanas: muchas poblaciones se reproducen en Chile y se desplazan hacia zonas más cálidas después de la cría. No forman parte de las clases de detección confirmadas del catálogo.\n\n## Qué hacer al observar una especie inesperada\n\nRegistrar fecha, hora, localidad, hábitat, número de individuos, comportamiento y fotografías desde una distancia respetuosa. Contrastar con guías y plataformas de ciencia ciudadana como eBird. No perseguir al ave para confirmar el registro. Una predicción del detector YOLO no equivale por sí sola a una identificación validada.\n','ROC; Fundación Conservación Marina; Boletín del Museo Nacional de Historia Natural; catálogo ObreVision','md','semilla','semilla:general:02_avistamientos_ocasionales',NULL,1,1,'81b8a1c4b48a4efc5fc6cb49f0c6d3165762f71ecaa96eb70f6923a13d7a9d47',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(20,'general',NULL,'Curiosidades y adaptaciones de las aves','# Curiosidades y adaptaciones de las aves\n\n## Aves que transportan a sus polluelos\n\nEl cisne de cuello negro, la huala y otros zambullidores pueden llevar a sus crías sobre el lomo, especialmente durante sus primeras etapas de vida. Así les ofrecen descanso y protección mientras nadan. No todas las aves acuáticas tienen esta conducta.\n\n## Picos que funcionan como herramientas\n\nEl pato cuchara filtra pequeñas partículas mediante su pico espatulado; el flamenco chileno filtra con el pico invertido; la becacina sondea barro; la garza grande captura presas con movimientos rápidos; el yeco usa la punta ganchuda para sujetar peces. La forma del pico está relacionada con cómo consigue alimento cada especie.\n\n## Aves que bucean y aves que comen en superficie\n\nEl pato rana, la huala, el blanquillo y el yeco se sumergen para conseguir alimento. El pato jergón y el pato cuchara suelen obtenerlo cerca de la superficie. El cisne alcanza plantas con el cuello, y la tagua combina natación y búsqueda de vegetación, incluso bajo el agua.\n\n## Por qué el flamenco es rosado\n\nEl flamenco chileno obtiene carotenoides de su alimentación. Su organismo incorpora esos pigmentos en las plumas. Los juveniles suelen ser más grises y el tono cambia según edad, dieta y estado del plumaje. El color rosado no demuestra por sí solo la salud de un individuo.\n\n## Por qué el yeco abre las alas\n\nEl yeco frecuentemente descansa con alas extendidas después de pescar bajo el agua. Esta postura favorece el secado del plumaje y puede relacionarse con regulación térmica. No significa necesariamente que esté herido ni amenazando a otros animales.\n\n## Por qué la lechuza vuela casi en silencio\n\nLa lechuza blanca posee estructuras especiales en sus plumas que reducen el ruido del vuelo. Su disco facial y oído especializado ayudan a localizar roedores incluso con poca luz. Las egagrópilas permiten conocer su dieta mediante huesos, pelos y restos que no digiere.\n\n## Aves que se escuchan antes de verse\n\nEl hued-hued del sur emite llamados potentes desde vegetación densa. La huala puede emitir sonidos parecidos a lamentos. El huairavo puede producir llamados ásperos y la lechuza blanca chillidos. Un sonido no debe identificarse únicamente por una comparación humana; conviene contrastarlo con grabaciones de referencia.\n\n## Por qué algunas aves cambian de apariencia\n\nLa gaviota de Franklin cambia su capucha negra según temporada. El pato rana macho adquiere un pico azul más intenso en reproducción. Jóvenes de huairavo son pardos mientras los adultos tienen gris, negro y ojos rojos. Las mudas, edad y sexo explican por qué una sola especie puede parecer diferente en dos imágenes.\n\n## Patas adaptadas a distintas superficies\n\nLos zambullidores tienen patas retrasadas con dedos lobulados; los patos tienen pies palmeados; la tagua posee lóbulos en sus dedos; las garzas tienen patas largas para vadear; el hued-hued posee patas fuertes para moverse por el suelo forestal. Estas adaptaciones permiten usar distintos nichos en un mismo paisaje.\n\n## Mitos: ¿todas las aves acuáticas son patos?\n\nNo. El yeco es un cormorán, la tagua es un rálido, huala y blanquillo son zambullidores y el cisne pertenece a la familia de los patos pero es un cisne. La forma de nadar por sí sola no determina la familia.\n\n## Mitos: ¿la lechuza anuncia desgracias?\n\nNo existe evidencia científica de que anuncie desgracias. Es una rapaz nocturna que caza roedores y forma parte del ecosistema. Sus llamados pueden resultar inquietantes para quien no los conoce, pero son comunicación animal.\n','Síntesis educativa a partir de fichas ObreVision y guías ROC','md','semilla','semilla:general:03_curiosidades',NULL,1,1,'328feda57e8c26a5643cd2caee3f901d10d5efdcc307885e519dfecf4d9fe672',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(21,'general',NULL,'Comportamiento, territorialidad y conflictos','# Comportamiento, territorialidad y conflictos\n\n## Cuáles son las aves más conflictivas del catálogo\n\nNo hay un estudio comparativo de agresividad en Angostura. Como ejemplos cualitativos de defensa territorial visible destacan la tagua común y el cisne de cuello negro, especialmente al criar. El pato rana puede competir durante el cortejo y la garza grande puede defender puntos de pesca. Esto no constituye un ranking medido ni significa que sean peligrosas para las personas.\n\n## Tagua común: defensa de territorio\n\nLa tagua común puede perseguir otras taguas y defender un sector del agua o un nido. Durante disputas puede batir alas, picotear o usar las patas. Estos episodios suelen relacionarse con reproducción, espacio y alimento. No debe provocarse una pelea para observarla.\n\n## Cisne de cuello negro: protección de polluelos\n\nEl cisne de cuello negro puede sisear, adoptar posturas de advertencia o perseguir a un intruso cerca del nido o las crías. Mantener distancia evita estrés y posibles lesiones. Un cisne que se aleja o mantiene el cuello bajo en actitud de alerta puede estar respondiendo a la presencia humana.\n\n## Pato rana, pato cuchara, jergón y anteojillo\n\nLos patos pueden competir por alimento, parejas y espacio. Los machos de pato rana muestran cortejos y pueden confrontar rivales. La competencia es natural y no significa que una especie esté intentando eliminar a otra. El pato anteojillo suele pasar más inadvertido y requiere ambientes bien conservados.\n\n## Garza grande y huairavo: competencia por presas\n\nLa garza grande puede desplazar a otras aves de una zona de pesca. El huairavo también puede disputar espacio en dormideros y colonias. La diferencia de actividad diaria y de hábitat permite que varias especies utilicen recursos del mismo humedal en horarios distintos.\n\n## Yeco y pesca: conflicto entre fauna y personas\n\nComo ave piscívora, el yeco puede consumir peces disponibles en instalaciones o ambientes usados por personas. Una preocupación por consumo de peces no demuestra por sí sola pérdidas económicas. Se necesita información del sitio, dieta, abundancia y medidas de manejo no lesivas. No se dispone de evidencia aquí para atribuir daño a la población de yecos de Angostura.\n\n## Gaviota de Franklin: bandadas y competencia\n\nLa gaviota de Franklin puede competir por alimento y espacio en bandadas. No conviene transferirle automáticamente conflictos urbanos descritos para la gaviota dominicana. Son especies distintas. Las concentraciones ruidosas forman parte de la vida social de muchas aves.\n\n## Playero de Baird, becacina y hued-hued: evitar molestias\n\nEl playero de Baird y la becacina suelen escapar ante amenazas. El hued-hued del sur defiende su territorio principalmente con llamadas y se oculta en el sotobosque. Hacerlos huir repetidamente consume energía y altera su conducta. No son animales que deban ser perseguidos para fotografiarlos.\n\n## Lechuza blanca: aliada del ecosistema\n\nLa lechuza caza roedores, lo cual puede beneficiar ambientes agrícolas y rurales. No es una plaga ni un mal presagio. El uso de rodenticidas puede exponerla indirectamente a sustancias tóxicas al consumir presas contaminadas.\n\n## Flamenco, huala y blanquillo: reproducción sensible\n\nLos flamencos necesitan sitios seguros para criar en colonia. Huala y blanquillo usan plataformas de vegetación que pueden verse afectadas por perturbaciones y variaciones del agua. La conducta de alarma o abandono temporal no debe utilizarse como entretenimiento.\n\n## Depredación y convivencia de las aves\n\nGarzas, yecos y zambullidores consumen presas animales; la lechuza consume pequeños vertebrados; otras aves filtran o comen plantas e invertebrados. La depredación es parte de las redes tróficas. La presencia de varias especies no implica que todas compitan por el mismo alimento.\n\n## Cómo actuar ante un ave que defiende su espacio\n\nNo acercarse, tocar, arrinconar ni alimentar. Alejarse de forma tranquila, permitir que las aves conserven una ruta de escape y respetar señalización del lugar. Mantener mascotas alejadas. Si hay un ave herida, comunicarlo a personal autorizado en lugar de manipularla.\n','Síntesis educativa; catálogo ObreVision; fichas ROC y Museo de Historia Natural de Concepción','md','semilla','semilla:general:04_comportamiento_conflictos',NULL,1,1,'5990ec65f73b57487888e0e523ae12fe28a4f1ca714eca9df09b507626f7b1b9',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(22,'general',NULL,'Cómo identificar y comparar las especies de ObreVision','# Cómo identificar y comparar las especies de ObreVision\n\n## Pato rana frente a pato cuchara\n\nEl pato rana de pico ancho tiene cola rígida, cuerpo compacto y bucea para comer; el macho reproductor puede mostrar pico azul. El pato cuchara tiene pico largo y espatulado y se alimenta filtrando agua superficial. Ambos son patos, pero se adaptan a maneras distintas de buscar alimento.\n\n## Pato jergón frente a pato anteojillo\n\nEl pato jergón grande tiene plumaje moteado y pico amarillo con negro. El pato anteojillo presenta una mancha blanca delante del ojo y se asocia con mayor frecuencia a ríos y lagos del sur con vegetación. El jergón es generalmente más extendido. El tamaño del ave por sí solo no permite identificarlas.\n\n## Pato jergón grande frente a jergón chico\n\nEl catálogo identifica al pato jergón como Anas georgica (jergón grande). El jergón chico (Anas flavirostris) es otra especie y no está incluido como clase separada en este catálogo. Ambos tienen pico amarillento y plumaje pardo; observar proporción de cuello, cabeza, pico y patrón corporal ayuda a distinguirlos.\n\n## Pato rana de pico ancho frente a pico delgado\n\nObreVision incluye Oxyura ferruginea, pato rana de pico ancho. Oxyura vittata es el pato rana de pico delgado, una especie diferente. Ambos pueden tener cola rígida y machos con pico azulado. La identificación requiere observar forma del pico, tamaño, patrón de cabeza y otros rasgos, no solo el color del pico.\n\n## Huala frente a blanquillo\n\nLa huala es un zambullidor mayor, de cuello largo y pico fuerte puntiagudo, a menudo con tonos rojizos en el cuello. El blanquillo es más compacto y claro, de pico fino y puede mostrar penachos auriculares. Ambos bucean, pero difieren en tamaño y tipo predominante de alimento.\n\n## Yeco frente a huala y tagua\n\nEl yeco es un cormorán de pico ganchudo que suele posarse con alas abiertas. La huala es un zambullidor con pico recto y puntiagudo. La tagua tiene pico corto claro, escudo frontal y cuerpo oscuro. Los tres pueden nadar o bucear, pero pertenecen a familias distintas.\n\n## Garza grande frente a huairavo\n\nLa garza grande es blanca y tiene cuello y patas muy largos; suele buscar presas en aguas someras. El huairavo es robusto, adulto gris con dorso negro y ojos rojos; a menudo está activo de noche. Las dos son garzas y pueden compartir ambientes.\n\n## Garza grande frente a garza chica\n\nLa garza grande (Ardea alba) suele mostrar pico amarillo y patas negras. La garza chica (Egretta thula), fuera del catálogo, es menor y típicamente presenta pico negro y pies amarillos. Los colores pueden variar en reproducción, de modo que se deben combinar características.\n\n## Playero de Baird frente a becacina\n\nEl playero de Baird tiene alas largas y pico relativamente fino y corto, y suele buscar alimento en superficies abiertas. La becacina presenta un pico mucho más largo, plumaje rayado y preferencia por vegetación o barro húmedo. El playero es migrante boreal; la becacina tiene movimientos principalmente sudamericanos.\n\n## Flamenco chileno frente a otros flamencos de Chile\n\nEl flamenco chileno posee patas grisáceas con articulaciones rosadas y pico con extensa zona negra. El flamenco andino (Phoenicoparrus andinus) muestra patas amarillas y el de James (Phoenicoparrus jamesi) presenta otras combinaciones de pico y plumaje. Los dos últimos no están en el catálogo ObreVision. Los juveniles y condiciones de luz pueden dificultar el diagnóstico.\n\n## Gaviota de Franklin frente a gaviota cáhuil\n\nAmbas pueden presentar cabeza oscura en reproducción. La gaviota de Franklin muestra un patrón característico de puntas alares negras y blancas y capucha parcial fuera de reproducción; la cáhuil (Chroicocephalus maculipennis) tiene un patrón alar diferente. Observar varias características es más seguro que usar solo el color de cabeza.\n\n## Lechuza blanca y hued-hued: dos aves no acuáticas\n\nLa lechuza es una rapaz nocturna de cara acorazonada que caza principalmente roedores. El hued-hued es un ave de bosque que se desplaza por la hojarasca y busca invertebrados. Ambos pueden vivir en el paisaje cercano a un humedal, pero ninguno es un pato ni un zambullidor.\n\n## Límites de identificación automática\n\nUna imagen borrosa, reflejos, juveniles, sombras y aves parcialmente ocultas pueden producir errores. Una detección del sistema no confirma por sí sola especie, sexo, edad, salud, abundancia ni reproducción. Si la evidencia no alcanza, la respuesta correcta es indicar incertidumbre y recomendar observar más rasgos.\n','Síntesis educativa basada en el catálogo ObreVision y fichas ornitológicas ROC','md','semilla','semilla:general:05_identificacion_comparaciones',NULL,1,1,'e09c49f17934a5f2122972c0206954a682f6b81bac85aa621b27ff839298791a',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(23,'general',NULL,'Humedales, conservación y observación responsable','# Humedales, conservación y observación responsable\n\n## Qué es un humedal y por qué importa\n\nLos humedales son ambientes donde el agua determina gran parte de las condiciones ecológicas. Incluyen lagunas, vegas, estuarios y otros sistemas. Proporcionan refugio, alimento, descanso y lugares de reproducción a muchas especies. Según sus características pueden retener sedimentos, almacenar agua y contribuir a procesos de depuración natural.\n\n## Por qué hay aves diferentes en un mismo humedal\n\nLa profundidad, vegetación y tipo de alimento crean microhábitats. Los playeros utilizan orillas expuestas, las garzas aguas someras, los zambullidores zonas de mayor profundidad y los patos distintos sectores según su dieta. El bosque de ribera permite que aves terrestres como el hued-hued habiten cerca del agua.\n\n## Amenazas para las aves acuáticas\n\nLa pérdida de humedales, contaminación, alteración de caudales, sequía, cambios abruptos de nivel, eliminación de vegetación, mascotas sueltas, residuos y enredos en redes pueden afectar a las aves. El impacto depende de la especie, etapa vital y condiciones del lugar. No se debe atribuir automáticamente una disminución a una única causa sin investigación.\n\n## Cambio climático y migración\n\nLas variaciones de temperatura, lluvia y disponibilidad de agua pueden cambiar fechas de reproducción y migración y alterar los lugares adecuados para descansar. El impacto no es igual en todas las especies. Se necesitan registros de varios años para detectar tendencias y distinguirlas de fluctuaciones naturales.\n\n## Categorías de conservación: LC, NT, VU, EN, CR\n\nLC significa Preocupación Menor; NT, Casi Amenazado; VU, Vulnerable; EN, En Peligro; CR, En Peligro Crítico. NT no equivale a VU. En el sistema UICN, VU, EN y CR constituyen las categorías amenazadas. LC no significa que todas las poblaciones estén seguras o que se permita dañarlas.\n\n## Conservación nacional frente a conservación global\n\nLa Lista Roja de UICN evalúa el riesgo de extinción y el RCE clasifica especies en el marco chileno. Las categorías pueden diferir por área, fecha y taxonomía. El catálogo local no indica siempre a qué sistema corresponde su etiqueta. Para respuestas legales o vigentes consultar el portal oficial de biodiversidad y la clasificación publicada correspondiente.\n\n## Especies que merecen atención especial en el catálogo\n\nEl pato anteojillo y el flamenco chileno figuran como Casi Amenazado (NT) en las referencias utilizadas. Su conservación se relaciona con ambientes acuáticos adecuados, la continuidad de hábitats y la reducción de perturbaciones. El playero de Baird y la gaviota de Franklin también dependen de una red de sitios internacionales, aunque no tengan necesariamente una categoría de amenaza elevada.\n\n## Cisne de cuello negro y calidad de agua\n\nEl caso del río Cruces, en el sur de Chile, ilustra cómo cambios graves en vegetación acuática y calidad del agua pueden afectar a los cisnes de cuello negro. Las aves que dependen de plantas sumergidas pueden abandonar sitios donde disminuye su alimento. Este antecedente no implica que Angostura presente el mismo problema.\n\n## Cómo visitar un observatorio sin alterar las aves\n\nUsar miradores o cámaras habilitadas, mantener distancia y silencio, evitar acercarse a nidos, no lanzar objetos ni utilizar reproducciones insistentes de cantos. No alimentar aves con pan ni otros alimentos humanos: puede modificar su conducta, concentrar individuos y deteriorar el agua. Evitar flash sobre fauna nocturna.\n\n## Qué hacer con un ave herida, muerta o enferma\n\nNo tocarla ni intentar capturarla. Mantener a personas y mascotas lejos y avisar a responsables del lugar o al Servicio Agrícola y Ganadero (SAG). No diagnosticar una enfermedad por su aspecto. Una ave que descansa, muda o seca sus alas no está necesariamente herida.\n\n## Ciencia ciudadana y registro de observaciones\n\nAnotar fecha, duración, lugar, cantidad de aves y método de observación. Una lista completa de aves detectadas y esfuerzo de búsqueda ayuda a estudiar distribución y abundancia. eBird es una plataforma de registros de aves; no es un sensor en vivo ni todos sus datos tienen el mismo nivel de validación.\n','Síntesis educativa; ROC; Ministerio del Medio Ambiente; Fundación Conservación Marina','md','semilla','semilla:general:06_humedales_conservacion',NULL,1,1,'59fc9693ee6aec767d225e14e5b72340bff8f95060a59f70944d8cbd479f73f9',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(24,'general',NULL,'Embalse Angostura y observación de aves en Biobío','# Embalse Angostura y observación de aves en Biobío\n\n## Dónde se encuentra el observatorio\n\nEl proyecto se vincula con el embalse de la Central Angostura, en el entorno de Santa Bárbara y Quilaco, Región del Biobío, Chile. El Centro de Visitantes cuenta con una experiencia de observación a distancia mediante cámaras orientadas a aves que utilizan la ensenada del embalse. Fuente: https://angosturadelbiobio.cl/?p=6070\n\n## Paisaje y ambientes asociados\n\nEl paisaje incluye agua abierta, orillas, vegetación ribereña y sectores de bosque. Cada ambiente ofrece oportunidades diferentes para fauna acuática y terrestre. Es razonable buscar garzas en áreas someras, zambullidores en aguas abiertas y aves de bosque en vegetación densa; eso no garantiza presencia actual.\n\n## Qué especies maneja ObreVision\n\nEl catálogo del asistente comprende cisne de cuello negro, pato jergón grande, tagua común, pato rana de pico ancho, pato cuchara, pato anteojillo, huala, blanquillo, playero de Baird, becacina común, garza grande, huairavo, lechuza blanca, hued-hued del sur, flamenco chileno, gaviota de Franklin y yeco. El listado es el universo de conocimiento del proyecto, no la totalidad de especies de la región.\n\n## Diferencia entre la lista del sistema y un avistamiento real\n\nUna ficha existente en el catálogo no significa que un ave esté visible ahora. Los términos común, frecuente y ocasional de ObreVision son etiquetas internas y no equivalen a porcentajes de detección obtenidos de censos. Para indicar presencia real se necesita una detección reciente confirmada o un registro fechado.\n\n## Qué es Quibar en ObreVision\n\nQuibar es el asistente educativo de ObreVision. Puede explicar biología de las aves, rasgos de identificación, hábitats, migración y observación responsable con el conocimiento disponible. No es un registro oficial de fauna ni sustituye a un especialista para confirmar un ejemplar dudoso.\n\n## Cómo orientar al visitante según la hora\n\nDe día se pueden buscar cisnes, taguas, patos, garzas y aves que bucean. En horas de poca luz aumenta la oportunidad de detectar aves de hábitos crepusculares o nocturnos como el huairavo y la lechuza. El hued-hued debe buscarse de manera respetuosa en sectores boscosos, no en agua abierta. El horario de visita real debe verificarse con el centro.\n\n## Límites de información local\n\nEste material no incluye series de censos de Angostura, números de parejas reproductivas, horarios oficiales, coordenadas de nidos ni fechas garantizadas de llegada. No deben inventarse datos sobre estos asuntos. Para una respuesta local precisa se requiere información del observatorio o de registros científicos fechados.\n','Angostura del Biobío; Colbún; catálogo ObreVision','md','semilla','semilla:general:07_angostura_biobio',NULL,1,1,'c6a2c87330cbaa48610d51a49b4668e535e64abc6b2023ab8253a18a6c2f8b7b',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20'),(25,'general',NULL,'Preguntas frecuentes y conceptos de ornitología','# Preguntas frecuentes y conceptos de ornitología\n\n## ¿Qué significa ave nativa, endémica y migratoria?\n\nNativa es una especie presente naturalmente en una región. Endémica se restringe a un área geográfica determinada. Migratoria realiza desplazamientos periódicos. Una especie puede ser nativa y migratoria a la vez. El hued-hued del sur habita Chile y Argentina, por lo que no es exclusivamente endémico de Chile.\n\n## ¿Por qué algunas aves vuelan en grupo?\n\nAgruparse facilita localizar alimento, detectar amenazas y aprovechar zonas de descanso. Algunas aves también vuelan en formaciones que pueden reducir el gasto energético. No todas forman una V ni todas las bandadas son migratorias.\n\n## ¿Por qué las aves no se hunden al nadar?\n\nEl aire retenido en plumas y sacos aéreos y la forma del cuerpo contribuyen a la flotabilidad. Los pies impulsan y dirigen. Los buceadores cuentan con adaptaciones que les permiten vencer la flotabilidad para sumergirse y buscar alimento.\n\n## ¿Se puede determinar cuántos años tiene un ave por su tamaño?\n\nNo de manera exacta. En algunas especies el plumaje permite distinguir juvenil, inmaduro y adulto, pero no conocer la edad precisa. La esperanza de vida varía por especie y condiciones; un valor máximo registrado no representa lo que vive normalmente cada ave.\n\n## ¿Por qué hay diferentes colores entre machos y hembras?\n\nEn especies con dimorfismo sexual, los sexos muestran diferencias de tamaño, color u otros rasgos. El pato rana de pico ancho es un ejemplo. En especies como el pato jergón grande las diferencias pueden ser sutiles. La edad y la muda también modifican la apariencia.\n\n## ¿Qué es el cortejo?\n\nEs un conjunto de conductas relacionadas con la formación de parejas y reproducción, como llamadas, exhibiciones, movimientos sincronizados o presentación de plumaje. No debe confundirse siempre con una pelea. Los comportamientos pueden cambiar según especie y época.\n\n## ¿Qué significa que un polluelo sea precoz?\n\nLas crías precoces salen del huevo relativamente desarrolladas y pueden moverse pronto, como muchos patitos y polluelos de cisne. Aun así necesitan cuidado y protección de los adultos. Las crías de otras especies, como muchas garzas, permanecen más tiempo dependientes en el nido.\n\n## ¿Una bandada de aves indica que va a llover?\n\nNo permite predecir por sí sola la lluvia. Las aves pueden reaccionar a viento, temperatura y otros cambios ambientales, pero agruparse también responde a alimentación, descanso o reproducción. Para un pronóstico hacen falta datos meteorológicos.\n\n## ¿Por qué no todas las especies aparecen al mismo tiempo?\n\nLas diferencias en migración, horario de actividad, alimento, vegetación, profundidad y comportamiento determinan qué aves utilizan cada ambiente. El esfuerzo de observación y la visibilidad también afectan los registros.\n\n## ¿Qué ave es la más importante del ecosistema?\n\nNo existe una única especie más importante. Cada ave cumple funciones distintas como consumo de vegetación, depredación de invertebrados, peces o roedores, y transporte de nutrientes. La diversidad de especies y hábitats contribuye al funcionamiento del ecosistema.\n\n## ¿Qué hacer si una respuesta no está respaldada por datos?\n\nDistinguir los datos conocidos de lo que no se puede determinar. Los periodos de migración son ventanas aproximadas. Las cifras de abundancia, fechas exactas, longevidad máxima, rutas precisas y registros en vivo deben tener fuentes específicas. No es correcto crear un valor para completar una respuesta.\n','Síntesis educativa basada en las fichas del corpus','md','semilla','semilla:general:08_preguntas_educativas',NULL,1,1,'4ec711a7a8c42df2e006fe13fb2fcf5d45901705e7e91bcfe6312221b527d92f',NULL,NULL,'2026-12-11 16:24:20','2026-12-11 16:24:20');
/*!40000 ALTER TABLE `asistente_conocimiento` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `asistente_reportes`
--

DROP TABLE IF EXISTS `asistente_reportes`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `asistente_reportes` (
  `id_reporte` bigint NOT NULL AUTO_INCREMENT,
  `uuid_reporte` char(36) NOT NULL,
  `creado_en` datetime NOT NULL,
  `recibido_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `pregunta` varchar(600) NOT NULL,
  `respuesta` text NOT NULL,
  `tipo` varchar(20) DEFAULT NULL,
  `ruta` varchar(20) DEFAULT NULL,
  `campo` varchar(40) DEFAULT NULL,
  `id_especie` int DEFAULT NULL,
  `especies` varchar(255) DEFAULT NULL,
  `origen_respuesta` varchar(160) DEFAULT NULL,
  `via` varchar(10) DEFAULT NULL,
  `generado` tinyint(1) NOT NULL DEFAULT '0',
  `estado` varchar(12) NOT NULL DEFAULT 'nuevo',
  `nota` varchar(1000) DEFAULT NULL,
  `revisado_por` int DEFAULT NULL,
  `revisado_en` datetime DEFAULT NULL,
  PRIMARY KEY (`id_reporte`),
  UNIQUE KEY `uq_asist_rep_uuid` (`uuid_reporte`),
  KEY `ix_asist_rep_estado` (`estado`,`creado_en`),
  KEY `fk_asist_rep_especie` (`id_especie`),
  CONSTRAINT `fk_asist_rep_especie` FOREIGN KEY (`id_especie`) REFERENCES `especies` (`id_especie`) ON DELETE SET NULL,
  CONSTRAINT `chk_asist_rep_estado` CHECK ((`estado` in (_utf8mb4'nuevo',_utf8mb4'revisado',_utf8mb4'corregido',_utf8mb4'descartado')))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;



--
-- Table structure for table `auditoria_eventos`
--

DROP TABLE IF EXISTS `auditoria_eventos`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `auditoria_eventos` (
  `id_evento` bigint NOT NULL AUTO_INCREMENT,
  `fecha_hora` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `id_usuario` int DEFAULT NULL,
  `usuario` varchar(50) DEFAULT NULL,
  `rol` varchar(30) DEFAULT NULL,
  `categoria` varchar(30) NOT NULL,
  `accion` varchar(60) NOT NULL,
  `resultado` enum('exito','fallo','denegado') NOT NULL DEFAULT 'exito',
  `entidad` varchar(60) DEFAULT NULL,
  `id_entidad` varchar(64) DEFAULT NULL,
  `descripcion` varchar(500) NOT NULL,
  `detalle` mediumtext,
  `equipo` varchar(120) DEFAULT NULL,
  PRIMARY KEY (`id_evento`),
  KEY `idx_auditoria_fecha` (`fecha_hora`),
  KEY `idx_auditoria_usuario_fecha` (`id_usuario`,`fecha_hora`),
  KEY `idx_auditoria_categoria_fecha` (`categoria`,`fecha_hora`),
  KEY `idx_auditoria_login` (`usuario`,`accion`,`fecha_hora`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;



--
-- Table structure for table `avistamientos`
--

DROP TABLE IF EXISTS `avistamientos`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `avistamientos` (
  `id_avistamiento` int NOT NULL AUTO_INCREMENT,
  `id_especie` int NOT NULL,
  `id_dispositivo` int DEFAULT NULL,
  `id_sesion` int DEFAULT NULL,
  `fecha_hora` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `confianza` decimal(5,2) DEFAULT NULL,
  `confianza_promedio` decimal(5,2) DEFAULT NULL,
  `cantidad_detectada` int NOT NULL DEFAULT '1',
  `origen` enum('video_pregrabado','camara','manual','otro') NOT NULL DEFAULT 'video_pregrabado',
  `fuente_video` varchar(255) DEFAULT NULL,
  `bbox` varchar(255) DEFAULT NULL,
  `valido` tinyint NOT NULL DEFAULT '1',
  `observacion` text,
  `validacion_avistamiento` enum('automatico','pendiente','validado','rechazado') NOT NULL DEFAULT 'automatico',
  `creado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `actualizado_en` datetime DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_avistamiento`),
  KEY `idx_avistamientos_especie_fecha` (`id_especie`,`fecha_hora`),
  KEY `idx_avistamientos_dispositivo` (`id_dispositivo`),
  KEY `idx_avistamientos_fecha` (`fecha_hora`),
  KEY `idx_avistamientos_valido` (`valido`),
  KEY `idx_avistamientos_sesion_fecha` (`id_sesion`,`fecha_hora`),
  CONSTRAINT `fk_avistamientos_dispositivo` FOREIGN KEY (`id_dispositivo`) REFERENCES `dispositivos` (`id_dispositivo`) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT `fk_avistamientos_especie` FOREIGN KEY (`id_especie`) REFERENCES `especies` (`id_especie`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_avistamientos_sesion` FOREIGN KEY (`id_sesion`) REFERENCES `sesiones_ia` (`id_sesion`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=67 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;



--
-- Datos de prueba para `avistamientos`
--

LOCK TABLES `avistamientos` WRITE;
INSERT INTO `avistamientos` VALUES (1,1,1,NULL,'2026-10-18 08:37:46',0.92,0.92,2,'video_pregrabado','video-prueba1.mp4','699,187,879,381',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-18 08:37:46',NULL),(2,1,1,NULL,'2026-10-18 08:38:47',0.92,0.92,1,'video_pregrabado','video-prueba1.mp4','546,158,828,424',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-18 08:38:47',NULL),(3,1,1,NULL,'2026-10-18 08:39:48',0.95,0.94,2,'video_pregrabado','video-prueba1.mp4','618,162,899,365',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-18 08:39:48',NULL),(4,1,1,NULL,'2026-10-18 08:40:49',0.95,0.95,2,'video_pregrabado','video-prueba1.mp4','611,149,788,300',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-18 08:40:49',NULL),(5,1,1,NULL,'2026-10-18 21:27:10',0.97,0.95,2,'video_pregrabado','video-prueba1.mp4','302,325,560,445',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-18 21:27:10',NULL),(6,1,1,NULL,'2026-10-18 23:40:49',0.92,0.92,2,'video_pregrabado','video-prueba1.mp4','699,187,879,381',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-18 23:40:49',NULL),(7,1,1,NULL,'2026-10-19 00:31:21',0.93,0.91,2,'video_pregrabado','video-prueba1.mp4','416,205,602,398',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-19 00:31:21',NULL),(8,1,1,NULL,'2026-10-19 00:32:22',0.80,0.77,2,'video_pregrabado','video-prueba1.mp4','494,153,733,444',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-19 00:32:22',NULL),(9,1,1,NULL,'2026-10-19 00:33:23',0.92,0.89,2,'video_pregrabado','video-prueba1.mp4','361,107,532,323',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-19 00:33:23',NULL),(10,1,1,NULL,'2026-10-19 00:34:24',0.92,0.86,2,'video_pregrabado','video-prueba1.mp4','725,172,1014,422',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-19 00:34:24',NULL),(11,1,1,NULL,'2026-10-19 00:35:25',0.92,0.92,2,'video_pregrabado','video-prueba1.mp4','299,223,470,320',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-19 00:35:25',NULL),(12,1,1,NULL,'2026-10-19 00:36:26',0.94,0.94,1,'video_pregrabado','video-prueba1.mp4','366,204,560,435',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-19 00:36:26',NULL),(13,1,1,NULL,'2026-10-19 00:37:35',0.93,0.91,2,'video_pregrabado','video-prueba1.mp4','416,205,602,398',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-19 00:37:35',NULL),(14,1,1,NULL,'2026-10-19 00:52:35',0.92,0.92,2,'video_pregrabado','video-prueba1.mp4','699,187,879,381',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-19 00:52:35',NULL),(15,1,1,NULL,'2026-10-21 21:50:57',0.97,0.95,2,'video_pregrabado','video-prueba1.mp4','302,325,560,445',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-21 21:50:57',NULL),(16,1,1,NULL,'2026-10-22 05:20:09',0.97,0.95,2,'video_pregrabado','video-prueba1.mp4','302,325,560,445',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-22 05:20:09',NULL),(17,1,1,NULL,'2026-10-23 22:29:29',0.97,0.95,2,'video_pregrabado','video-prueba1.mp4','217,306,435,521',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-23 22:29:29',NULL),(18,1,1,NULL,'2026-10-23 22:30:31',0.91,0.91,1,'video_pregrabado','video-prueba1.mp4','419,217,583,450',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-23 22:30:31',NULL),(19,1,1,NULL,'2026-10-24 02:08:56',0.97,0.95,2,'video_pregrabado','video-prueba1.mp4','302,325,560,445',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-24 02:08:56',NULL),(20,1,1,NULL,'2026-10-24 07:36:29',0.90,0.89,2,'video_pregrabado','video-prueba1.mp4','410,168,665,435',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-24 07:36:29',NULL),(21,1,1,NULL,'2026-10-24 08:04:19',0.97,0.95,2,'video_pregrabado','video-prueba1.mp4','302,325,560,445',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-24 08:04:19',NULL),(22,1,1,NULL,'2026-10-24 08:05:29',0.94,0.93,2,'video_pregrabado','video-prueba1.mp4','383,328,628,438',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-24 08:05:29',NULL),(23,1,1,NULL,'2026-10-24 08:13:53',0.97,0.95,2,'video_pregrabado','video-prueba1.mp4','302,325,560,445',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-24 08:13:53',NULL),(24,1,1,NULL,'2026-10-24 08:15:04',0.90,0.88,2,'video_pregrabado','video-prueba1.mp4','513,168,989,445',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-24 08:15:04',NULL),(25,1,1,NULL,'2026-10-24 08:16:14',0.96,0.95,2,'video_pregrabado','video-prueba1.mp4','795,166,1121,387',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-24 08:16:14',NULL),(26,1,1,NULL,'2026-10-24 08:17:15',0.95,0.94,2,'video_pregrabado','video-prueba1.mp4','682,143,943,408',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-24 08:17:15',NULL),(27,1,1,NULL,'2026-10-24 08:32:30',0.97,0.95,2,'video_pregrabado','video-prueba1.mp4','302,325,560,445',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-24 08:32:30',NULL),(28,1,1,NULL,'2026-10-24 08:56:39',0.97,0.95,2,'video_pregrabado','video-prueba1.mp4','302,325,560,445',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-24 08:56:39',NULL),(29,1,1,NULL,'2026-10-24 08:57:49',0.89,0.82,3,'video_pregrabado','video-prueba1.mp4','698,154,943,423',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-24 08:57:49',NULL),(30,1,1,NULL,'2026-10-24 08:58:50',0.95,0.91,2,'video_pregrabado','video-prueba1.mp4','812,189,1023,414',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-24 08:58:50',NULL),(31,1,1,NULL,'2026-10-24 09:00:00',0.95,0.94,2,'video_pregrabado','video-prueba1.mp4','645,234,987,402',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-24 09:00:00',NULL),(32,1,1,NULL,'2026-10-24 09:38:22',0.93,0.91,2,'video_pregrabado','video-prueba1.mp4','416,205,602,398',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-24 09:38:22',NULL),(33,1,1,NULL,'2026-10-25 10:01:40',0.97,0.95,2,'video_pregrabado','video-prueba1.mp4','660,179,954,393',1,'Registro operativo generado automáticamente por Sistema 1 IA.','automatico','2026-10-25 10:01:40',NULL),(34,3,1,NULL,'2026-11-22 21:03:09',0.92,0.83,1,'video_pregrabado','Tagua.mp4','625,283,964,690',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-22 21:03:09',NULL),(35,1,1,NULL,'2026-11-22 21:09:38',0.97,0.97,2,'video_pregrabado','video-prueba1.mp4','220,133,431,498',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-22 21:09:38',NULL),(36,1,1,NULL,'2026-11-22 21:10:39',0.97,0.94,2,'video_pregrabado','video-prueba1.mp4','259,108,480,419',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-22 21:10:39',NULL),(37,1,1,NULL,'2026-11-22 21:11:41',0.97,0.92,2,'video_pregrabado','video-prueba1.mp4','484,240,734,454',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-22 21:11:41',NULL),(38,1,1,NULL,'2026-11-22 21:12:42',0.97,0.91,2,'video_pregrabado','video-prueba1.mp4','346,149,806,384',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-22 21:12:42',NULL),(39,1,1,NULL,'2026-11-22 21:13:44',0.97,0.92,1,'video_pregrabado','video-prueba1.mp4','366,192,580,442',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-22 21:13:44',NULL),(40,1,1,NULL,'2026-11-22 21:14:45',0.97,0.93,2,'video_pregrabado','video-prueba1.mp4','324,144,488,381',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-22 21:14:45',NULL),(41,1,1,NULL,'2026-11-22 21:27:24',0.97,0.97,2,'video_pregrabado','video-prueba1.mp4','691,98,884,377',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-22 21:27:24',NULL),(42,1,1,NULL,'2026-11-22 21:37:45',0.97,0.97,2,'video_pregrabado','video-prueba1.mp4','146,115,423,418',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-22 21:37:45',NULL),(43,2,1,NULL,'2026-11-22 21:38:15',0.94,0.90,2,'video_pregrabado','Pato_jergon.mp4','66,916,337,1237',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-22 21:38:15',NULL),(44,16,1,NULL,'2026-11-22 21:38:41',0.95,0.94,3,'video_pregrabado','Gaviota_franklin.mp4','478,1022,1023,1448',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-22 21:38:41',NULL),(45,1,1,NULL,'2026-11-22 21:39:11',0.90,0.78,23,'video_pregrabado','Cisne_cuelloNigga.mp4','311,570,590,693',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-22 21:39:11',NULL),(46,4,1,NULL,'2026-11-22 21:39:31',0.93,0.92,1,'video_pregrabado','Pato_rana2.mp4','487,357,1368,601',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-22 21:39:31',NULL),(47,4,1,NULL,'2026-11-22 21:41:14',0.93,0.92,1,'video_pregrabado','Pato_rana2.mp4','907,332,1399,570',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-22 21:41:14',NULL),(48,1,1,NULL,'2026-11-22 21:48:10',0.97,0.96,2,'video_pregrabado','video-prueba1.mp4','199,217,418,482',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-22 21:48:10',NULL),(49,1,1,NULL,'2026-11-24 04:24:48',0.93,0.92,24,'video_pregrabado','Cisne_cuelloNigga.mp4','5,191,173,319',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-24 04:24:48',NULL),(50,1,1,NULL,'2026-11-24 22:39:19',0.97,0.93,2,'video_pregrabado','video-prueba1.mp4','212,308,447,547',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-24 22:39:19',NULL),(51,1,1,NULL,'2026-11-24 22:40:21',0.97,0.93,2,'video_pregrabado','video-prueba1.mp4','193,106,476,409',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-24 22:40:21',NULL),(52,1,1,NULL,'2026-11-25 03:20:45',0.97,0.92,1,'video_pregrabado','video-prueba1.mp4','456,207,617,448',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-25 03:20:45',NULL),(53,1,1,NULL,'2026-11-25 03:24:30',0.97,0.97,2,'video_pregrabado','video-prueba1.mp4','616,140,984,371',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-25 03:24:30',NULL),(54,1,1,NULL,'2026-11-25 05:55:54',0.97,0.94,2,'video_pregrabado','video-prueba1.mp4','118,128,573,339',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-25 05:55:54',NULL),(55,1,1,NULL,'2026-11-25 05:57:28',0.97,0.93,2,'video_pregrabado','video-prueba1.mp4','161,172,606,374',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-25 05:57:28',NULL),(56,1,1,NULL,'2026-11-25 19:47:29',0.97,0.97,2,'video_pregrabado','video-prueba1.mp4','222,229,436,517',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-25 19:47:29',NULL),(57,1,1,NULL,'2026-11-25 19:48:31',0.97,0.97,2,'video_pregrabado','video-prueba1.mp4','706,110,894,381',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-25 19:48:31',NULL),(58,7,1,NULL,'2026-11-25 19:50:39',0.96,0.95,1,'video_pregrabado','Huala.mp4','679,608,1210,913',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-25 19:50:39',NULL),(59,7,1,NULL,'2026-11-25 19:52:22',0.96,0.95,1,'video_pregrabado','Huala.mp4','693,583,1213,911',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-25 19:52:22',NULL),(60,1,1,NULL,'2026-11-25 21:11:18',0.97,0.97,2,'video_pregrabado','video-prueba1.mp4','444,270,673,435',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-25 21:11:18',NULL),(61,4,1,NULL,'2026-11-26 21:51:56',0.93,0.92,1,'video_pregrabado','Pato_rana2.mp4','444,408,1282,856',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-26 21:51:56',NULL),(62,4,1,NULL,'2026-11-26 21:55:32',0.90,0.89,1,'video_pregrabado','Pato_rana2.mp4','383,324,1348,721',1,'Detección automática YOLO con seguimiento estable; requiere validación humana si corresponde.','automatico','2026-11-26 21:55:32',NULL),(63,1,1,NULL,'2026-11-27 02:59:54',0.97,0.97,2,'video_pregrabado','video-prueba1.mp4','408,164,672,447',1,'ObreVision IA 1389ee0e-57fc-4c99-ae7b-79573d92ec73','automatico','2026-11-27 03:02:17',NULL),(64,4,1,NULL,'2026-11-27 03:00:33',0.93,0.92,1,'video_pregrabado','Pato_rana2.mp4','877,368,1345,598',1,'ObreVision IA 349e3aeb-2790-42c0-b1f9-c36f9c1f1d12','automatico','2026-11-27 03:02:17',NULL),(65,1,1,NULL,'2026-11-27 03:02:51',0.97,0.96,2,'video_pregrabado','video-prueba1.mp4','276,188,693,421',1,'ObreVision IA cb9a3959-be47-4f95-9111-689344c64a47','automatico','2026-11-27 03:02:52',NULL),(66,7,1,NULL,'2026-12-11 17:28:15',0.96,0.95,1,'video_pregrabado','Huala.mp4','594,564,1072,933',1,'ObreVision IA aec65b87-87e4-46ad-8e6b-549e61a784ff','automatico','2026-12-11 17:28:19',NULL);
UNLOCK TABLES;

--
-- Table structure for table `avistamientos_recientes`
--

DROP TABLE IF EXISTS `avistamientos_recientes`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `avistamientos_recientes` (
  `id_reciente` int NOT NULL AUTO_INCREMENT,
  `id_avistamiento` int DEFAULT NULL,
  `id_especie` int NOT NULL,
  `id_dispositivo` int DEFAULT NULL,
  `codigo_modelo` varchar(100) DEFAULT NULL,
  `fecha_hora` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `confianza_maxima` decimal(5,2) DEFAULT NULL,
  `confianza_promedio` decimal(5,2) DEFAULT NULL,
  `cantidad_detectada` int NOT NULL DEFAULT '1',
  `origen` enum('video_pregrabado','camara','manual','otro') NOT NULL DEFAULT 'video_pregrabado',
  `fuente_video` varchar(255) DEFAULT NULL,
  `bbox` varchar(255) DEFAULT NULL,
  `imagen_blob` mediumblob,
  `tipo_mime` varchar(100) DEFAULT NULL,
  `peso_kb` int DEFAULT NULL,
  `ancho_px` int DEFAULT NULL,
  `alto_px` int DEFAULT NULL,
  `expira_en` datetime DEFAULT NULL,
  `creado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `ruta_relativa` varchar(500) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin DEFAULT NULL,
  `version_recurso` int unsigned NOT NULL DEFAULT '1',
  `sha256` char(64) CHARACTER SET ascii COLLATE ascii_bin DEFAULT NULL,
  `tamano_bytes` bigint unsigned DEFAULT NULL,
  PRIMARY KEY (`id_reciente`),
  KEY `idx_recientes_fecha` (`fecha_hora`),
  KEY `idx_recientes_expira` (`expira_en`),
  KEY `idx_recientes_especie` (`id_especie`),
  KEY `idx_recientes_codigo` (`codigo_modelo`),
  KEY `idx_recientes_avistamiento` (`id_avistamiento`),
  KEY `idx_recientes_dispositivo` (`id_dispositivo`),
  CONSTRAINT `fk_recientes_avistamiento` FOREIGN KEY (`id_avistamiento`) REFERENCES `avistamientos` (`id_avistamiento`),
  CONSTRAINT `fk_recientes_dispositivo` FOREIGN KEY (`id_dispositivo`) REFERENCES `dispositivos` (`id_dispositivo`),
  CONSTRAINT `fk_recientes_especie` FOREIGN KEY (`id_especie`) REFERENCES `especies` (`id_especie`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;



--
-- Table structure for table `categorias_aves`
--

DROP TABLE IF EXISTS `categorias_aves`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `categorias_aves` (
  `id_categoria` int NOT NULL AUTO_INCREMENT,
  `nombre_categoria` varchar(100) NOT NULL,
  `descripcion` text,
  `visible` tinyint NOT NULL DEFAULT '1',
  `estado_registro` enum('activo','deshabilitado','pendiente_eliminacion') NOT NULL DEFAULT 'activo',
  `creado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `actualizado_en` datetime DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_categoria`),
  UNIQUE KEY `uq_categorias_nombre` (`nombre_categoria`)
) ENGINE=InnoDB AUTO_INCREMENT=9 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `categorias_aves`
--

LOCK TABLES `categorias_aves` WRITE;
/*!40000 ALTER TABLE `categorias_aves` DISABLE KEYS */;
INSERT INTO `categorias_aves` VALUES (1,'Aves acuáticas','Aves vinculadas a lagunas, embalses, humedales y cuerpos de agua.',1,'activo','2026-10-18 07:38:28',NULL),(2,'Aves de ribera y orilla','Aves observadas cerca de riberas, vegas, lagunas y márgenes de cuerpos de agua.',1,'activo','2026-10-18 07:38:28',NULL),(3,'Aves migratorias o playeras','Especies asociadas a desplazamientos estacionales y zonas ribereñas.',1,'activo','2026-10-18 07:38:28',NULL),(4,'Aves nocturnas y crepusculares','Aves activas principalmente durante la noche o el crepúsculo.',1,'activo','2026-10-18 07:38:28',NULL),(5,'Rapaces diurnas','Aves de presa observadas principalmente durante el día.',1,'activo','2026-10-18 07:38:28',NULL),(6,'Aves de bosque y matorral','Especies características de bosques y vegetación arbustiva.',1,'activo','2026-10-18 07:38:28',NULL),(7,'Aves comunes o generalistas','Especies presentes en diversos entornos naturales o intervenidos.',1,'activo','2026-10-18 07:38:28',NULL),(8,'Aves raras u ocasionales','Especies de ocurrencia menos frecuente o que pueden requerir validación.',1,'activo','2026-10-18 07:38:28',NULL);
/*!40000 ALTER TABLE `categorias_aves` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `configuracion_interactiva`
--

DROP TABLE IF EXISTS `configuracion_interactiva`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `configuracion_interactiva` (
  `clave` varchar(80) NOT NULL,
  `valor_json` json NOT NULL,
  `revision` int unsigned NOT NULL DEFAULT '1',
  `actualizado_por` varchar(50) DEFAULT NULL,
  `actualizado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`clave`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;



--
-- Table structure for table `configuracion_sistema`
--

DROP TABLE IF EXISTS `configuracion_sistema`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `configuracion_sistema` (
  `clave` varchar(80) NOT NULL,
  `valor` varchar(500) NOT NULL,
  `actualizado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `actualizado_por` varchar(50) DEFAULT NULL,
  PRIMARY KEY (`clave`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `configuracion_sistema`
--

LOCK TABLES `configuracion_sistema` WRITE;
/*!40000 ALTER TABLE `configuracion_sistema` DISABLE KEYS */;
INSERT INTO `configuracion_sistema` VALUES ('esquema_version','2026.11-obregestor','2026-11-02 02:32:58','sistema'),('respaldo_auto_activo','1','2026-11-02 02:32:58','sistema'),('respaldo_auto_alcance','general','2026-11-02 02:32:58','sistema'),('respaldo_auto_frecuencia_horas','24','2026-11-02 02:32:58','sistema'),('respaldo_auto_retencion','10','2026-11-02 02:32:58','sistema'),('respaldo_directorio','','2026-11-02 02:32:58','sistema');
/*!40000 ALTER TABLE `configuracion_sistema` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `contenidos_minijuego`
--

DROP TABLE IF EXISTS `contenidos_minijuego`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `contenidos_minijuego` (
  `id_contenido` bigint unsigned NOT NULL AUTO_INCREMENT,
  `codigo_panel` varchar(32) NOT NULL,
  `tipo_contenido` varchar(32) NOT NULL,
  `id_especie` int DEFAULT NULL,
  `id_recurso` bigint unsigned DEFAULT NULL,
  `datos_json` json NOT NULL,
  `orden` int unsigned NOT NULL DEFAULT '1',
  `activo` tinyint(1) NOT NULL DEFAULT '1',
  `creado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `actualizado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_contenido`),
  KEY `idx_contenidos_juego` (`codigo_panel`,`activo`,`orden`),
  KEY `idx_contenidos_especie` (`id_especie`),
  KEY `fk_contenidos_recurso` (`id_recurso`),
  CONSTRAINT `fk_contenidos_especie` FOREIGN KEY (`id_especie`) REFERENCES `especies` (`id_especie`) ON DELETE SET NULL,
  CONSTRAINT `fk_contenidos_recurso` FOREIGN KEY (`id_recurso`) REFERENCES `recursos_interactivos` (`id_recurso`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `contenidos_minijuego`
--

LOCK TABLES `contenidos_minijuego` WRITE;
/*!40000 ALTER TABLE `contenidos_minijuego` DISABLE KEYS */;
/*!40000 ALTER TABLE `contenidos_minijuego` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `corridas_evaluacion_ia`
--

DROP TABLE IF EXISTS `corridas_evaluacion_ia`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `corridas_evaluacion_ia` (
  `id_corrida` bigint unsigned NOT NULL AUTO_INCREMENT,
  `nombre_modelo` varchar(150) NOT NULL,
  `hash_modelo_sha256` char(64) DEFAULT NULL,
  `nombre_dataset` varchar(255) NOT NULL,
  `particion` enum('train','val','test','externo','otro') NOT NULL,
  `hash_manifiesto` char(64) DEFAULT NULL,
  `imgsz` int unsigned DEFAULT NULL,
  `umbral_confianza` decimal(7,6) DEFAULT NULL,
  `umbral_iou` decimal(7,6) DEFAULT NULL,
  `imagenes_evaluadas` int unsigned DEFAULT NULL,
  `instancias_anotadas` int unsigned DEFAULT NULL,
  `precision_global` decimal(7,6) DEFAULT NULL,
  `recall_global` decimal(7,6) DEFAULT NULL,
  `map50_global` decimal(7,6) DEFAULT NULL,
  `map50_95_global` decimal(7,6) DEFAULT NULL,
  `archivo_origen` varchar(500) DEFAULT NULL,
  `notas` text,
  `evaluado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_corrida`),
  KEY `idx_corrida_modelo_fecha` (`nombre_modelo`,`evaluado_en`),
  KEY `idx_corrida_dataset_particion` (`nombre_dataset`,`particion`),
  CONSTRAINT `chk_corrida_map50` CHECK (((`map50_global` is null) or (`map50_global` between 0 and 1))),
  CONSTRAINT `chk_corrida_map5095` CHECK (((`map50_95_global` is null) or (`map50_95_global` between 0 and 1))),
  CONSTRAINT `chk_corrida_precision` CHECK (((`precision_global` is null) or (`precision_global` between 0 and 1))),
  CONSTRAINT `chk_corrida_recall` CHECK (((`recall_global` is null) or (`recall_global` between 0 and 1)))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;



--
-- Table structure for table `dispositivos`
--

DROP TABLE IF EXISTS `dispositivos`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `dispositivos` (
  `id_dispositivo` int NOT NULL AUTO_INCREMENT,
  `nombre_dispositivo` varchar(100) NOT NULL,
  `tipo_sistema` enum('sistema_1_ia','sistema_2_interactivo','sistema_3_admin') NOT NULL,
  `descripcion` text,
  `ubicacion` varchar(150) DEFAULT NULL,
  `activo` tinyint NOT NULL DEFAULT '1',
  `creado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `actualizado_en` datetime DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP,
  `uuid_instalacion` char(36) DEFAULT NULL,
  PRIMARY KEY (`id_dispositivo`),
  UNIQUE KEY `uq_dispositivos_uuid_instalacion` (`uuid_instalacion`),
  KEY `idx_dispositivos_tipo_activo` (`tipo_sistema`,`activo`)
) ENGINE=InnoDB AUTO_INCREMENT=16 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;



--
-- Datos de prueba para `dispositivos`
--

LOCK TABLES `dispositivos` WRITE;
INSERT INTO `dispositivos` VALUES (1,'Sistema 1 - Detección IA','sistema_1_ia','Equipo local utilizado para reproducir video y ejecutar detección IA.','Centro de Visitantes Angostura',0,'2026-10-18 08:37:46',NULL,NULL);
UNLOCK TABLES;

--
-- Table structure for table `especies`
--

DROP TABLE IF EXISTS `especies`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `especies` (
  `id_especie` int NOT NULL AUTO_INCREMENT,
  `id_categoria` int DEFAULT NULL,
  `nombre_comun` varchar(120) NOT NULL,
  `nombre_cientifico` varchar(150) DEFAULT NULL,
  `codigo_modelo` varchar(100) DEFAULT NULL,
  `descripcion` text,
  `habitat` text,
  `alimentacion` text,
  `estado_conservacion` varchar(100) DEFAULT NULL,
  `actividad` enum('diurna','nocturna','crepuscular','mixta') NOT NULL DEFAULT 'diurna',
  `tipo_presencia` enum('comun','frecuente','ocasional','rara','requiere_validacion') NOT NULL DEFAULT 'frecuente',
  `reconocible_ia` tinyint NOT NULL DEFAULT '0',
  `prioridad_ia` enum('alta','media','baja','no_aplica') NOT NULL DEFAULT 'no_aplica',
  `es_destacada` tinyint NOT NULL DEFAULT '0',
  `dato_curioso` text,
  `validacion_local` enum('pendiente','guia','registro_fotografico','especialista') NOT NULL DEFAULT 'pendiente',
  `visible` tinyint NOT NULL DEFAULT '1',
  `estado_registro` enum('activo','deshabilitado','pendiente_eliminacion') NOT NULL DEFAULT 'activo',
  `creado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `actualizado_en` datetime DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP,
  `participa_minijuegos` tinyint(1) NOT NULL DEFAULT '1',
  `foto_minijuego_id` int DEFAULT NULL,
  `juegos_especie` varchar(100) DEFAULT NULL,
  PRIMARY KEY (`id_especie`),
  UNIQUE KEY `uq_especies_codigo_modelo` (`codigo_modelo`),
  KEY `idx_especies_categoria` (`id_categoria`),
  KEY `idx_especies_reconocible_ia` (`reconocible_ia`),
  KEY `idx_especies_visible` (`visible`),
  CONSTRAINT `fk_especies_categoria` FOREIGN KEY (`id_categoria`) REFERENCES `categorias_aves` (`id_categoria`) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=18 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `especies`
--

LOCK TABLES `especies` WRITE;
/*!40000 ALTER TABLE `especies` DISABLE KEYS */;
INSERT INTO `especies` VALUES (1,1,'Cisne de cuello negro','Cygnus Melancoryphus','cisne_cuello_negro','Ave acuática grande, inconfundible por su cuerpo blanco, cuello negro y una llamativa carúncula (protuberancia) roja en la base del pico.','Lagos, lagunas y humedales de aguas tranquilas, dulces o salobres.','Principalmente vegetariano. Come algas, plantas acuáticas tiernas y ocasionalmente pequeños invertebrados.','Preocupación Menor (LC)','diurna','comun',1,'alta',1,'Los padres suelen llevar a sus crías (polluelos) montadas en la espalda mientras nadan para protegerlas y darles calor.','pendiente',1,'activo','2026-10-18 07:52:45','2026-12-11 17:07:31',1,3,'where,zoom,song,identify,image,quiz'),(2,1,'Pato jergón','Anas georgica','pato_jergon','Pato de tamaño mediano con plumaje pardo moteado para camuflarse. Destaca su pico amarillo con la punta negra.','Muy adaptable. Habita en humedales, ríos, lagos y tranques agrícolas a lo largo de casi todo el país.','Omnívoro. Consume semillas, pastos, insectos acuáticos y pequeños crustáceos.','Preocupación Menor (LC)','diurna','comun',1,'alta',1,'Es uno de los patos más abundantes de Chile. Cuando vuela en bandada, suele ir formando líneas o una \"V\" irregular.','pendiente',1,'activo','2026-10-18 07:52:45','2026-10-29 01:42:53',1,NULL,NULL),(3,1,'Tagua común','Fulica armillata','tagua_comun','Ave acuática robusta de plumaje negro ceniciento. Destaca su escudete (frente) amarillo y pico amarillento con manchas rojas.','Lagunas y humedales con abundante vegetación en las orillas (como totoras o juncos) para esconderse.','Brotes tiernos de vegetación acuática, semillas y algunos pequeños invertebrados del barro.','Preocupación Menor (LC)','diurna','comun',1,'alta',1,'Son pésimas voladoras desde el reposo. Para despegar, necesitan tomar vuelo corriendo un largo trecho sobre el agua chapoteando con sus grandes patas.','pendiente',1,'activo','2026-10-18 07:52:45','2026-10-29 01:42:53',1,NULL,NULL),(4,1,'Pato rana','Oxyura ferruginea','pato_rana','Pato buceador pequeño. En época reproductiva, el macho luce un hermoso color castaño rojizo y un pico azul celeste brillante.','Lagunas profundas y cuerpos de agua dulce con aguas tranquilas.','Semillas, raíces acuáticas e insectos bentónicos (del fondo del agua).','Preocupación Menor (LC)','diurna','frecuente',1,'no_aplica',0,'El macho de esta especie posee el órgano reproductivo más largo en proporción a su cuerpo de todas las aves vertebradas.','pendiente',1,'activo','2026-10-18 07:55:15','2026-11-22 19:02:59',1,NULL,NULL),(5,1,'Pato cuchara','Spatula platalea','pato_cuchara','Pato de tamaño medio, absolutamente inconfundible por su enorme y desproporcionado pico oscuro en forma de espátula.','Lagunas someras (poco profundas) y humedales costeros ricos en nutrientes.','Filtra plancton, microorganismos y semillas del limo y barro acuático.','Preocupación Menor (LC)','diurna','frecuente',1,'no_aplica',0,'Su peculiar pico tiene pequeñas lamelas (como los dientes de una peineta) en los bordes que funcionan como una red perfecta para filtrar su comida del agua lodosa.','pendiente',1,'activo','2026-10-18 07:55:15','2026-11-22 19:02:59',1,NULL,NULL),(6,1,'Pato anteojillo','Speculanas specularis',NULL,'Pato de tonos pardos y cobrizos oscuros. Su marca registrada es una gran mancha blanca ovalada delante del ojo y otra en la garganta.','Ríos correntosos y lagos rodeados de bosques, principalmente en el sur de Chile.','Semillas, hojas de plantas acuáticas y pequeños invertebrados.','Casi Amenazado (NT)','diurna','ocasional',0,'no_aplica',1,'Su vocalización es muy particular; en lugar de hacer el típico graznido de pato, emite un sonido similar al ladrido de un perro pequeño.','pendiente',1,'activo','2026-10-18 07:55:15','2026-10-29 01:42:53',1,NULL,NULL),(7,1,'Huala','Podiceps major','huala','Ave zambullidora grande y elegante, de cuello largo con tonos rojizos y un pico muy afilado como una daga.','Lagos abiertos, estuarios y zonas costeras marinas tranquilas.','Principalmente carnívora. Caza peces pequeños, pancoras (cangrejos) y alevines.','Preocupación Menor (LC)','diurna','frecuente',1,'no_aplica',1,'Construyen nidos flotantes usando algas y juncos, los cuales anclan a la vegetación acuática para que no se los lleve la corriente.','pendiente',1,'activo','2026-10-18 07:55:15','2026-11-22 19:02:59',1,NULL,NULL),(8,1,'Blanquillo','Podiceps occipitalis',NULL,'Zambullidor pequeño de plumaje gris muy claro (casi blanco). En su cabeza tiene un penacho de plumas amarillentas detrás del ojo.','Lagunas altoandinas en verano y lagos de tierras bajas o costas en invierno.','Crustáceos pequeños, insectos acuáticos y sus larvas.','Preocupación Menor (LC)','diurna','frecuente',0,'no_aplica',0,'Tienen las patas ubicadas muy atrás en su cuerpo; esto los hace extremadamente torpes para caminar en tierra, pero los convierte en buceadores excepcionales.','pendiente',1,'activo','2026-10-18 07:57:33','2026-10-29 01:42:53',1,NULL,NULL),(9,3,'Playero de Baird','Calidris bairdii',NULL,'Ave playera pequeña de tonos pardos escamosos en el dorso, pecho claro y patas cortas y negras.','Orillas fangosas de lagos, humedales y playas arenosas.','Insectos, pequeños moluscos y crustáceos que picotea rápidamente en el barro húmedo.','Preocupación Menor (LC)','diurna','frecuente',0,'no_aplica',0,'Es un \"maratonista\" extremo. Es un ave migratoria que cría en el Ártico y viaja miles de kilómetros hasta la Patagonia chilena cada año.','pendiente',1,'activo','2026-10-18 07:57:33','2026-10-29 01:42:53',1,NULL,NULL),(10,2,'Becacina','Gallinago magellanica',NULL,'Ave de humedal con un plumaje pardo muy críptico (camuflado) y un pico extremadamente largo y recto.','Vegas, pantanos, pastizales inundados y orillas de riachuelos.','Lombrices, insectos y larvas que extrae sondeando profundamente en el barro blando.','Preocupación Menor (LC)','crepuscular','comun',0,'no_aplica',0,'En sus vuelos de cortejo caen en picada, y el aire pasando por las plumas de su cola genera un sonido vibrante idéntico al balido de una oveja.','pendiente',1,'activo','2026-10-18 07:57:33','2026-10-29 01:42:53',1,NULL,NULL),(11,2,'Garza grande','Ardea alba',NULL,'Garza alta y muy esbelta. Plumaje completamente blanco puro, con patas negras y un largo pico amarillo.','Orillas de ríos, lagos, humedales y estuarios buscando alimento en aguas someras.','Peces, ranas, reptiles pequeños y roedores.','Preocupación Menor (LC)','diurna','comun',0,'no_aplica',1,'Durante la época de cría, le crecen plumas largas y sedosas en la espalda llamadas \"aigrettes\", que en el pasado las pusieron al borde de la extinción porque se usaban para adornar sombreros.','pendiente',1,'activo','2026-10-18 07:57:33','2026-10-29 01:42:53',1,NULL,NULL),(12,4,'Huairavo','Nycticorax nycticorax',NULL,'Garza de hábitos principalmente nocturnos, cuerpo robusto, corona oscura y ojos rojizos.','Humedales, riberas y sectores con vegetación densa.','Peces, anfibios, crustáceos e insectos.','Preocupación Menor (LC)','nocturna','frecuente',0,'no_aplica',1,'Su característico canto nocturno forma parte de diversas tradiciones populares del sur de Chile.','pendiente',1,'activo','2026-10-18 07:57:40',NULL,1,NULL,NULL),(13,4,'Lechuza blanca','Tyto alba',NULL,'Ave rapaz nocturna de tonos pálidos y dorados, inconfundible por su rostro aplanado en forma de corazón.','Bosques abiertos, zonas agrícolas, graneros viejos y campanarios de iglesias.','Estrictamente carnívora. Principalmente ratones y pequeños roedores silvestres.','Preocupación Menor (LC)','nocturna','frecuente',0,'no_aplica',1,'Tienen bordes aserrados especiales en las plumas de sus alas que rompen la turbulencia del aire, permitiéndoles volar en absoluto silencio para sorprender a sus presas.','pendiente',1,'activo','2026-10-18 07:57:40','2026-10-29 01:42:53',1,NULL,NULL),(14,6,'Hued hued del sur','Pteroptochos tarnii',NULL,'Ave de sotobosque, de tamaño mediano y aspecto regordete. Color castaño oscuro con parche rufo en el pecho, patas grandes y cola levantada.','Exclusivo de los bosques húmedos templados del sur de Chile, moviéndose por el suelo entre la vegetación densa y quilas.','Insectos, gusanos, escarabajos y semillas que busca escarbando agresivamente la hojarasca.','Preocupación Menor (LC)','diurna','frecuente',0,'no_aplica',1,'Su nombre es una onomatopeya perfecta. Su canto territorial resuena fuertemente en el bosque como un potente \"¡huet-huet!\".','pendiente',1,'activo','2026-10-18 07:57:40','2026-10-29 01:42:53',1,NULL,NULL),(15,8,'Flamenco chileno','Phoenicopterus chilensis',NULL,'Ave inconfundible, alta y estilizada. De cuello y patas larguísimas, plumaje rosado pálido y \"rodillas\" (articulaciones) rojas.','Salares altoandinos, lagunas someras, salobres y algunos estuarios costeros.','Microalgas y pequeños crustáceos planctónicos que filtra del fango.','Casi Amenazado (NT)','diurna','ocasional',0,'no_aplica',1,'No nacen rosados; nacen grises. El color rosado lo adquieren de los pigmentos (carotenoides) presentes en los pequeños crustáceos de los que se alimentan.','pendiente',1,'activo','2026-10-18 07:57:40','2026-11-27 02:11:37',1,NULL,NULL),(16,3,'Gaviota de Franklin','Leucophaeus pipixcan','gaviota_de_franklin',NULL,NULL,NULL,NULL,'diurna','frecuente',1,'no_aplica',0,NULL,'pendiente',1,'activo','2026-11-22 19:42:38',NULL,1,NULL,NULL),(17,1,'Yeco','Nannopterum brasilianum','yeco','hoila','','','','diurna','frecuente',1,'no_aplica',0,'','pendiente',1,'activo','2026-11-22 19:42:38','2026-11-25 04:37:37',1,NULL,NULL);
/*!40000 ALTER TABLE `especies` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `evaluaciones_ia`
--

DROP TABLE IF EXISTS `evaluaciones_ia`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `evaluaciones_ia` (
  `id_evaluacion` bigint NOT NULL AUTO_INCREMENT,
  `modelo` varchar(120) NOT NULL,
  `especie_esperada` varchar(100) NOT NULL DEFAULT '',
  `especie_detectada` varchar(100) NOT NULL DEFAULT '',
  `resultado` enum('TP','FP','FN') NOT NULL,
  `contexto` enum('alejamiento','manada','postura_rara','otro') NOT NULL DEFAULT 'otro',
  `fuente` varchar(150) DEFAULT NULL,
  `detalle` varchar(250) DEFAULT NULL,
  `evaluado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_evaluacion`),
  KEY `idx_eval_contexto` (`contexto`,`resultado`),
  KEY `idx_eval_modelo_fecha` (`modelo`,`evaluado_en`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;



--
-- Table structure for table `eventos_interaccion`
--

DROP TABLE IF EXISTS `eventos_interaccion`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `eventos_interaccion` (
  `id_evento` bigint unsigned NOT NULL AUTO_INCREMENT,
  `id_dispositivo` int DEFAULT NULL,
  `sesion_anonima` char(36) DEFAULT NULL,
  `tipo_evento` varchar(48) NOT NULL,
  `codigo_juego` varchar(32) DEFAULT NULL,
  `id_categoria` int DEFAULT NULL,
  `id_especie` int DEFAULT NULL,
  `resultado` varchar(32) DEFAULT NULL,
  `duracion_ms` int unsigned DEFAULT NULL,
  `valor` decimal(12,3) DEFAULT NULL,
  `detalle_json` json DEFAULT NULL,
  `fecha_hora` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_evento`),
  KEY `idx_evento_fecha` (`tipo_evento`,`fecha_hora`),
  KEY `idx_evento_juego` (`codigo_juego`,`fecha_hora`),
  KEY `idx_evento_especie` (`id_especie`,`fecha_hora`),
  KEY `idx_evento_dispositivo` (`id_dispositivo`,`fecha_hora`),
  KEY `fk_evento_categoria` (`id_categoria`),
  CONSTRAINT `fk_evento_categoria` FOREIGN KEY (`id_categoria`) REFERENCES `categorias_aves` (`id_categoria`) ON DELETE SET NULL,
  CONSTRAINT `fk_evento_dispositivo` FOREIGN KEY (`id_dispositivo`) REFERENCES `dispositivos` (`id_dispositivo`) ON DELETE SET NULL,
  CONSTRAINT `fk_evento_especie` FOREIGN KEY (`id_especie`) REFERENCES `especies` (`id_especie`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;



--
-- Table structure for table `imagenes_especies`
--

DROP TABLE IF EXISTS `imagenes_especies`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `imagenes_especies` (
  `id_imagen` int NOT NULL AUTO_INCREMENT,
  `id_especie` int NOT NULL,
  `tipo_imagen` enum('icono','ficha') NOT NULL DEFAULT 'ficha',
  `sexo` enum('no_especificado','macho','hembra') NOT NULL DEFAULT 'no_especificado',
  `orden` int NOT NULL DEFAULT '1',
  `nombre_archivo` varchar(255) NOT NULL,
  `tipo_mime` varchar(100) NOT NULL,
  `imagen_blob` mediumblob NOT NULL,
  `peso_kb` int DEFAULT NULL,
  `ancho_px` int DEFAULT NULL,
  `alto_px` int DEFAULT NULL,
  `es_principal` tinyint NOT NULL DEFAULT '0',
  `activo` tinyint NOT NULL DEFAULT '1',
  `creado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `actualizado_en` datetime DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP,
  `ruta_relativa` varchar(500) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin DEFAULT NULL,
  `version_recurso` int unsigned NOT NULL DEFAULT '1',
  `sha256` char(64) CHARACTER SET ascii COLLATE ascii_bin DEFAULT NULL,
  `tamano_bytes` bigint unsigned DEFAULT NULL,
  PRIMARY KEY (`id_imagen`),
  UNIQUE KEY `uq_imagen_especie_tipo_sexo_orden` (`id_especie`,`tipo_imagen`,`sexo`,`orden`),
  KEY `idx_imagenes_tipo` (`tipo_imagen`),
  KEY `idx_imagenes_activo` (`activo`),
  CONSTRAINT `fk_imagenes_especie` FOREIGN KEY (`id_especie`) REFERENCES `especies` (`id_especie`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `chk_imagenes_orden` CHECK ((((`tipo_imagen` = _utf8mb4'icono') and (`orden` = 1)) or ((`tipo_imagen` = _utf8mb4'ficha') and (`orden` between 1 and 3))))
) ENGINE=InnoDB AUTO_INCREMENT=65 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `imagenes_especies`
--

LOCK TABLES `imagenes_especies` WRITE;
/*!40000 ALTER TABLE `imagenes_especies` DISABLE KEYS */;
INSERT INTO `imagenes_especies` VALUES (3,1,'ficha','macho',1,'Macho_1_obrevision_ficha_v1.jpg','image/jpeg','',128,1024,768,0,1,'2026-10-29 01:59:15','2026-12-11 16:24:37','especies/1/imagenes/macho/3-v1-5e126e463328aca1.jpg',1,'5e126e463328aca1a08546268bbda4fdc914af054ff02b8fb397d554b21297f4',130956),(4,1,'ficha','macho',2,'Macho_2_obrevision_ficha_v1.jpg','image/jpeg','',146,1024,768,0,1,'2026-10-29 01:59:24','2026-12-11 16:24:37','especies/1/imagenes/macho/4-v1-4b687d0c33cf07fc.jpg',1,'4b687d0c33cf07fc06275bcd12b3e735fb89afd5161570878ebaf9380b37c13c',149164),(5,1,'ficha','macho',3,'Macho_3_obrevision_ficha_v1.jpg','image/jpeg','',115,1024,768,0,1,'2026-10-29 01:59:28','2026-12-11 16:24:37','especies/1/imagenes/macho/5-v1-c8eb07acbb5dc32f.jpg',1,'c8eb07acbb5dc32fc2451fd3233bb5082b7f208cfc02dd92048abbfca3c03bed',117343),(6,1,'ficha','hembra',1,'Hembra_1_obrevision_ficha_v1.jpg','image/jpeg','',155,1024,768,0,1,'2026-10-29 01:59:34','2026-12-11 16:24:37','especies/1/imagenes/hembra/6-v1-0e91481b7b37a7a0.jpg',1,'0e91481b7b37a7a0f621d3b6eba321f306ca12a53ddb7a4ff5f8f68038a644ec',157992),(7,1,'ficha','hembra',2,'Hembra_2_obrevision_ficha_v1.jpg','image/jpeg','',227,1024,768,0,1,'2026-10-29 01:59:37','2026-12-11 16:24:37','especies/1/imagenes/hembra/7-v1-635390df68067783.jpg',1,'635390df680677832e485b75385b91ea9147be27be03dcc395ac6d0154f0ffb1',232224),(8,1,'ficha','hembra',3,'Hembra_3_obrevision_ficha_v1.jpg','image/jpeg','',186,1024,768,0,1,'2026-10-29 01:59:41','2026-12-11 16:24:37','especies/1/imagenes/hembra/8-v1-a30e0af6b25a019a.jpg',1,'a30e0af6b25a019a4d52f8bd237c81ff4a3350db72a8788c3cad16bab5c96054',189736),(9,2,'ficha','macho',1,'Macho_1_obrevision_ficha_v1.jpg','image/jpeg','',148,1024,768,0,1,'2026-10-29 02:03:17','2026-12-11 16:24:37','especies/2/imagenes/macho/9-v1-76cdfd937f8aae62.jpg',1,'76cdfd937f8aae62f4979adba563f2caae4e48c7634b88ae7b77db6750148484',151302),(10,2,'ficha','hembra',1,'Hembra_1_obrevision_ficha_v1.jpg','image/jpeg','',176,1024,768,0,1,'2026-10-29 02:03:22','2026-12-11 16:24:37','especies/2/imagenes/hembra/10-v1-cd59b139f14da54b.jpg',1,'cd59b139f14da54b99670dc38eb9a8e74d35a715855edbbc5a0d453e207afd30',180084),(11,3,'ficha','macho',1,'Macho_1_obrevision_ficha_v1.jpg','image/jpeg','',180,1024,768,0,1,'2026-10-29 02:03:32','2026-12-11 16:24:37','especies/3/imagenes/macho/11-v1-5b518c549f6c1c53.jpg',1,'5b518c549f6c1c535f0ef652c557c8a3586212b2c7da5dc5d2eb3c6dbb958f46',184291),(12,3,'ficha','hembra',1,'Hembra_1_obrevision_ficha_v1.jpg','image/jpeg','',95,1024,768,0,1,'2026-10-29 02:03:36','2026-12-11 16:24:37','especies/3/imagenes/hembra/12-v1-fc8a2ef6c34def2b.jpg',1,'fc8a2ef6c34def2b75641a27e97fecb714505533223b8610e953edc4f447a0e9',96646),(13,4,'ficha','macho',1,'Macho_1_obrevision_ficha_v1.jpg','image/jpeg','',171,1024,768,0,1,'2026-10-29 02:03:51','2026-12-11 16:24:37','especies/4/imagenes/macho/13-v1-c1e775f2e9f4a45a.jpg',1,'c1e775f2e9f4a45a71c01d8dd01641c907f5f577535a0750feac0b52f1b117cb',174903),(14,4,'ficha','hembra',1,'Hembra_1_obrevision_ficha_v1.jpg','image/jpeg','',208,1024,768,0,1,'2026-10-29 02:03:55','2026-12-11 16:24:37','especies/4/imagenes/hembra/14-v1-ca96a19817f70669.jpg',1,'ca96a19817f70669f65beea33f9540211fcc7b57ec947ddfc4f06763bdd4433e',212680),(16,8,'icono','no_especificado',1,'Blanquillo Macho_obrevision_icono_v1.png','image/png','',202,512,512,1,1,'2026-10-29 05:31:14','2026-12-11 16:24:37','especies/8/iconos/16-v1-e48098b0ca43da39.png',1,'e48098b0ca43da3925e3adff60122d2b2ff0e0c6d2e3c46236f6bf074acbc826',206711),(17,15,'icono','no_especificado',1,'Flamenco chileno Macho_obrevision_icono_v1.png','image/png','',126,512,512,1,1,'2026-10-29 05:31:30','2026-12-11 16:24:37','especies/15/iconos/17-v1-539aa26262d3ffff.png',1,'539aa26262d3ffff0edc7fdcc0aa8c41a505eecdf0b354e64ea0f88eee726c29',128683),(18,11,'icono','no_especificado',1,'Garza grande Macho_obrevision_icono_v1.png','image/png','',150,512,512,1,1,'2026-10-29 05:31:49','2026-12-11 16:24:37','especies/11/iconos/18-v1-fe7f4d5c9a1a8795.png',1,'fe7f4d5c9a1a8795e86e9705334ac83d416ecad192e8c4978fe7bbb361f5627b',152720),(19,9,'icono','no_especificado',1,'Playero de Baird Macho_obrevision_icono_v1.png','image/png','',174,512,512,1,1,'2026-10-29 05:32:15','2026-12-11 16:24:37','especies/9/iconos/19-v1-df95a27097a07ad3.png',1,'df95a27097a07ad3833bc3cb60423ed160defe363188e785af45f041fb932554',177395),(20,5,'icono','no_especificado',1,'Pato cuchara Macho_obrevision_icono_v1.png','image/png','',145,512,512,1,1,'2026-10-29 05:32:23','2026-12-11 16:24:37','especies/5/iconos/20-v1-a2c41dd0814851ce.png',1,'a2c41dd0814851cec12d2ade80f6b667df1414fc29d308ea861cf789fef09a4a',148421),(22,2,'icono','no_especificado',1,'Pato jergón Macho_obrevision_icono_v1.png','image/png','',159,512,512,1,1,'2026-10-29 05:37:51','2026-12-11 16:24:37','especies/2/iconos/22-v1-22de796ef1828e1f.png',1,'22de796ef1828e1f0a4953d818152bc10514373b20b17a2f87e5c108fbd0a07c',161883),(23,3,'icono','no_especificado',1,'Tagua comun Macho_obrevision_icono_v1.png','image/png','',131,512,512,1,1,'2026-10-29 05:38:01','2026-12-11 16:24:37','especies/3/iconos/23-v1-f9308ba28242ce7d.png',1,'f9308ba28242ce7df669ab8dd77a5287245f25c5eef74b72a211000185eeac3c',133916),(24,4,'icono','no_especificado',1,'Pato rana Macho_obrevision_icono_v1.png','image/png','',184,512,512,1,1,'2026-10-29 05:38:14','2026-12-11 16:24:37','especies/4/iconos/24-v1-4dc7db6d4b0f47d7.png',1,'4dc7db6d4b0f47d70a2dd7deaccb27fe3d26c9d958ebe848fe5b70a9927616e1',187846),(25,6,'icono','no_especificado',1,'Pato anteojillo Macho_obrevision_icono_v1.png','image/png','',156,512,512,1,1,'2026-10-29 05:38:29','2026-12-11 16:24:37','especies/6/iconos/25-v1-112081667c79ffcc.png',1,'112081667c79ffcca0a92118412fcfe96e79411337ea96884663f6880c3b6ba7',159676),(26,7,'icono','no_especificado',1,'Huala Macho_obrevision_icono_v1.png','image/png','',191,512,512,1,1,'2026-10-29 05:38:38','2026-12-11 16:24:37','especies/7/iconos/26-v1-217a1b0bc5fc1e7a.png',1,'217a1b0bc5fc1e7adc2896e26716f101f935687e415828b3fa015587bc739379',195330),(27,10,'icono','no_especificado',1,'Becacina Macho_obrevision_icono_v1.png','image/png','',212,512,512,1,1,'2026-10-29 05:38:50','2026-12-11 16:24:37','especies/10/iconos/27-v1-4c99d3801935954e.png',1,'4c99d3801935954ef376284ef73b6c9347d8ad0eef38843d0a923b0814304eb9',216420),(28,12,'icono','no_especificado',1,'Huairavo Macho_obrevision_icono_v1.png','image/png','',198,512,512,1,1,'2026-10-29 05:39:02','2026-12-11 16:24:37','especies/12/iconos/28-v1-410c02215f03dad9.png',1,'410c02215f03dad919a7562ca3ac28c5f349b8490c71611d7c96e575802b52e1',202033),(29,14,'icono','no_especificado',1,'Hued hued del sur Macho_obrevision_icono_v1.png','image/png','',160,512,512,1,1,'2026-10-29 05:39:11','2026-12-11 16:24:37','especies/14/iconos/29-v1-8c10bc5fd9587cf7.png',1,'8c10bc5fd9587cf7e6a259103671917bf68c7abc195f3903ff0a9cf4957bd087',162884),(30,13,'icono','no_especificado',1,'Lechuda blanca Macho_obrevision_icono_v1.png','image/png','',189,512,512,1,1,'2026-10-29 06:05:38','2026-12-11 16:24:37','especies/13/iconos/30-v1-5e77be9048adfb13.png',1,'5e77be9048adfb13db4e1307b98389d9ec37c8620281ca48184b872c6fe67f42',192696),(58,16,'icono','no_especificado',1,'58-v1-8acf70b695315040.png','image/png','',15,512,512,1,1,'2026-11-25 05:08:57','2026-11-26 23:52:44','especies/16/iconos/58-v1-8acf70b695315040.png',1,'8acf70b695315040c4d0f6586c53e9c793b67b94f9fe1f84040058b64ff34fc5',14367),(63,17,'icono','no_especificado',1,'63-v1-8acf70b695315040.png','image/png','',15,512,512,1,1,'2026-11-27 02:15:18','2026-11-27 02:15:18','especies/17/iconos/63-v1-8acf70b695315040.png',1,'8acf70b695315040c4d0f6586c53e9c793b67b94f9fe1f84040058b64ff34fc5',14367),(64,1,'icono','no_especificado',1,'64-v1-1db048c2f901cdf3.png','image/png','',349,512,512,1,1,'2026-12-11 17:06:30','2026-12-11 17:06:30','especies/1/iconos/64-v1-1db048c2f901cdf3.png',1,'1db048c2f901cdf3fb040fc66cd0eda49439162fdf5c4c13fbd59a49ebeda590',357173);
/*!40000 ALTER TABLE `imagenes_especies` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `metricas_evaluacion_especie`
--

DROP TABLE IF EXISTS `metricas_evaluacion_especie`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `metricas_evaluacion_especie` (
  `id_metrica_especie` bigint unsigned NOT NULL AUTO_INCREMENT,
  `id_corrida` bigint unsigned NOT NULL,
  `codigo_modelo` varchar(100) NOT NULL,
  `id_especie` int DEFAULT NULL,
  `imagenes` int unsigned DEFAULT NULL,
  `instancias` int unsigned DEFAULT NULL,
  `precision_val` decimal(7,6) DEFAULT NULL,
  `recall_val` decimal(7,6) DEFAULT NULL,
  `map50_val` decimal(7,6) DEFAULT NULL,
  `map50_95_val` decimal(7,6) DEFAULT NULL,
  PRIMARY KEY (`id_metrica_especie`),
  UNIQUE KEY `uq_eval_especie_codigo` (`id_corrida`,`codigo_modelo`),
  KEY `idx_eval_especie_id` (`id_especie`,`id_corrida`),
  CONSTRAINT `fk_eval_especie_corrida` FOREIGN KEY (`id_corrida`) REFERENCES `corridas_evaluacion_ia` (`id_corrida`) ON DELETE CASCADE,
  CONSTRAINT `fk_eval_especie_especie` FOREIGN KEY (`id_especie`) REFERENCES `especies` (`id_especie`) ON DELETE SET NULL,
  CONSTRAINT `chk_metrica_map50` CHECK (((`map50_val` is null) or (`map50_val` between 0 and 1))),
  CONSTRAINT `chk_metrica_map5095` CHECK (((`map50_95_val` is null) or (`map50_95_val` between 0 and 1))),
  CONSTRAINT `chk_metrica_precision` CHECK (((`precision_val` is null) or (`precision_val` between 0 and 1))),
  CONSTRAINT `chk_metrica_recall` CHECK (((`recall_val` is null) or (`recall_val` between 0 and 1)))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;



--
-- Table structure for table `metricas_rendimiento_ia`
--

DROP TABLE IF EXISTS `metricas_rendimiento_ia`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `metricas_rendimiento_ia` (
  `id_metrica` bigint NOT NULL AUTO_INCREMENT,
  `id_sesion` int NOT NULL,
  `intervalo_inicio` datetime NOT NULL,
  `intervalo_fin` datetime NOT NULL,
  `cantidad_muestras_hardware` smallint unsigned NOT NULL DEFAULT '0',
  `cpu_proceso_media_pct` decimal(5,2) DEFAULT NULL,
  `cpu_proceso_max_pct` decimal(5,2) DEFAULT NULL,
  `cpu_sistema_media_pct` decimal(5,2) DEFAULT NULL,
  `ram_proceso_media_mb` decimal(12,2) DEFAULT NULL,
  `ram_proceso_max_mb` decimal(12,2) DEFAULT NULL,
  `gpu_utilizacion_media_pct` decimal(5,2) DEFAULT NULL,
  `gpu_utilizacion_max_pct` decimal(5,2) DEFAULT NULL,
  `vram_utilizada_media_mb` decimal(12,2) DEFAULT NULL,
  `vram_utilizada_max_mb` decimal(12,2) DEFAULT NULL,
  `temperatura_gpu_media_c` decimal(6,2) DEFAULT NULL,
  `temperatura_gpu_max_c` decimal(6,2) DEFAULT NULL,
  `temperatura_cpu_media_c` decimal(6,2) DEFAULT NULL,
  `temperatura_cpu_max_c` decimal(6,2) DEFAULT NULL,
  `fotogramas_analizados` int unsigned NOT NULL DEFAULT '0',
  `inferencia_media_ms` decimal(12,3) DEFAULT NULL,
  `inferencia_max_ms` decimal(12,3) DEFAULT NULL,
  `eventos_ia_registrados` int unsigned NOT NULL DEFAULT '0',
  `detecciones_reportadas` int unsigned NOT NULL DEFAULT '0',
  `confianza_media_eventos` decimal(5,4) DEFAULT NULL,
  `confianza_minima_eventos` decimal(5,4) DEFAULT NULL,
  `confianza_maxima_eventos` decimal(5,4) DEFAULT NULL,
  `cantidad_minima_por_evento` int unsigned DEFAULT NULL,
  `cantidad_maxima_por_evento` int unsigned DEFAULT NULL,
  `creado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_metrica`),
  UNIQUE KEY `uq_metricas_sesion_inicio` (`id_sesion`,`intervalo_inicio`),
  KEY `idx_metricas_intervalo_inicio` (`intervalo_inicio`),
  CONSTRAINT `fk_metricas_rendimiento_sesion` FOREIGN KEY (`id_sesion`) REFERENCES `sesiones_ia` (`id_sesion`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `chk_metricas_confianza_maxima` CHECK (((`confianza_maxima_eventos` is null) or (`confianza_maxima_eventos` between 0 and 1))),
  CONSTRAINT `chk_metricas_confianza_media` CHECK (((`confianza_media_eventos` is null) or (`confianza_media_eventos` between 0 and 1))),
  CONSTRAINT `chk_metricas_confianza_minima` CHECK (((`confianza_minima_eventos` is null) or (`confianza_minima_eventos` between 0 and 1))),
  CONSTRAINT `chk_metricas_intervalo_positivo` CHECK ((`intervalo_fin` > `intervalo_inicio`))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;



--
-- Table structure for table `minijuegos_config`
--

DROP TABLE IF EXISTS `minijuegos_config`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `minijuegos_config` (
  `id_minijuego` int NOT NULL AUTO_INCREMENT,
  `tipo_juego` enum('quiz','ahorcado','identificacion','memoria','otro') NOT NULL DEFAULT 'quiz',
  `codigo_panel` varchar(32) DEFAULT NULL,
  `titulo` varchar(150) NOT NULL,
  `descripcion` text,
  `id_especie` int DEFAULT NULL,
  `id_categoria` int DEFAULT NULL,
  `dificultad` enum('facil','media','dificil') NOT NULL DEFAULT 'facil',
  `tiempo_limite_segundos` int DEFAULT NULL,
  `activo` tinyint NOT NULL DEFAULT '1',
  `creado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `actualizado_en` datetime DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_minijuego`),
  UNIQUE KEY `uq_minijuegos_codigo_panel` (`codigo_panel`),
  KEY `idx_minijuegos_especie` (`id_especie`),
  KEY `idx_minijuegos_categoria` (`id_categoria`),
  CONSTRAINT `fk_minijuegos_categoria` FOREIGN KEY (`id_categoria`) REFERENCES `categorias_aves` (`id_categoria`) ON DELETE SET NULL,
  CONSTRAINT `fk_minijuegos_especie` FOREIGN KEY (`id_especie`) REFERENCES `especies` (`id_especie`) ON DELETE SET NULL
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `minijuegos_config`
--

LOCK TABLES `minijuegos_config` WRITE;
/*!40000 ALTER TABLE `minijuegos_config` DISABLE KEYS */;
INSERT INTO `minijuegos_config` VALUES (1,'otro','where','¿Dónde está el ave?','Encuentra un ave en la escena del hábitat.',NULL,NULL,'media',NULL,1,'2026-11-21 22:02:44',NULL),(2,'otro','zoom','Zoom misterioso','Identifica el ave a partir de una fotografía ampliada.',NULL,NULL,'media',NULL,1,'2026-11-21 22:02:44',NULL),(3,'otro','song','¿Quién canta?','Reconoce el canto de las aves; audio local en el panel.',NULL,NULL,'media',NULL,1,'2026-11-21 22:02:44',NULL),(4,'identificacion','identify','¿Qué ave viste?','Identifica una especie mediante rasgos observados.',NULL,NULL,'media',NULL,1,'2026-11-21 22:02:44',NULL),(5,'identificacion','image','¿Qué ave es?','Reconoce la especie mediante una imagen.',NULL,NULL,'media',NULL,1,'2026-11-21 22:02:44',NULL),(6,'quiz','quiz','Desafío de preguntas','Responde preguntas educativas sobre las aves.',NULL,NULL,'media',NULL,1,'2026-11-21 22:02:44',NULL);
/*!40000 ALTER TABLE `minijuegos_config` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `preguntas_quiz`
--

DROP TABLE IF EXISTS `preguntas_quiz`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `preguntas_quiz` (
  `id_pregunta` int NOT NULL AUTO_INCREMENT,
  `id_especie` int DEFAULT NULL,
  `id_categoria` int DEFAULT NULL,
  `pregunta` text NOT NULL,
  `alternativa_a` varchar(255) NOT NULL,
  `alternativa_b` varchar(255) NOT NULL,
  `alternativa_c` varchar(255) NOT NULL,
  `alternativa_d` varchar(255) NOT NULL,
  `respuesta_correcta` enum('A','B','C','D') NOT NULL,
  `dificultad` enum('facil','media','dificil') NOT NULL DEFAULT 'facil',
  `activo` tinyint NOT NULL DEFAULT '1',
  `creado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `actualizado_en` datetime DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_pregunta`),
  KEY `idx_quiz_especie` (`id_especie`),
  KEY `idx_quiz_categoria` (`id_categoria`),
  CONSTRAINT `fk_quiz_categoria` FOREIGN KEY (`id_categoria`) REFERENCES `categorias_aves` (`id_categoria`) ON DELETE SET NULL,
  CONSTRAINT `fk_quiz_especie` FOREIGN KEY (`id_especie`) REFERENCES `especies` (`id_especie`) ON DELETE SET NULL
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `preguntas_quiz`
--

LOCK TABLES `preguntas_quiz` WRITE;
/*!40000 ALTER TABLE `preguntas_quiz` DISABLE KEYS */;
INSERT INTO `preguntas_quiz` VALUES (1,1,1,'¿Cuál es el color principal del plumaje del cuerpo del cisne de cuello negro (excluyendo su cuello y cabeza)?','Negro','Blanco','Gris','Marrón','B','facil',1,'2026-10-22 04:42:24',NULL),(2,NULL,NULL,'¿Qué estructura distintiva posee el cisne de cuello negro en la base de su pico?','Una cresta amarilla','Una mancha azul','Un saco gular negro','Un carúncula roja','D','dificil',1,'2026-10-22 04:43:13',NULL),(3,NULL,NULL,'¿Cuál es el área de distribución natural de esta especie?','El cono sur de Sudamérica','El cono de Norteamérica','El centro de la sabana africana','El sudeste del continente asiático','A','media',1,'2026-10-22 04:44:04','2026-10-22 04:48:27');
/*!40000 ALTER TABLE `preguntas_quiz` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `recursos_interactivos`
--

DROP TABLE IF EXISTS `recursos_interactivos`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `recursos_interactivos` (
  `id_recurso` bigint unsigned NOT NULL AUTO_INCREMENT,
  `clave` varchar(140) NOT NULL,
  `tipo` enum('fondo_categoria','fondo_general','icono_categoria','icono_interfaz','audio_especie','audio_ambiente','audio_interfaz','audio_juego','imagen_juego','marca','otro') NOT NULL,
  `id_categoria` int DEFAULT NULL,
  `id_especie` int DEFAULT NULL,
  `titulo` varchar(150) DEFAULT NULL,
  `nombre_archivo` varchar(255) NOT NULL,
  `tipo_mime` varchar(100) NOT NULL,
  `contenido_blob` mediumblob NOT NULL,
  `peso_bytes` bigint unsigned DEFAULT NULL,
  `sha256` char(64) DEFAULT NULL,
  `revision` int unsigned NOT NULL DEFAULT '1',
  `activo` tinyint(1) NOT NULL DEFAULT '1',
  `actualizado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  `creado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `ruta_relativa` varchar(500) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin DEFAULT NULL,
  PRIMARY KEY (`id_recurso`),
  UNIQUE KEY `uq_recursos_clave` (`clave`),
  KEY `idx_recursos_categoria` (`id_categoria`,`tipo`,`activo`),
  KEY `idx_recursos_especie` (`id_especie`,`tipo`,`activo`),
  CONSTRAINT `fk_recursos_categoria` FOREIGN KEY (`id_categoria`) REFERENCES `categorias_aves` (`id_categoria`) ON DELETE SET NULL,
  CONSTRAINT `fk_recursos_especie` FOREIGN KEY (`id_especie`) REFERENCES `especies` (`id_especie`) ON DELETE SET NULL
) ENGINE=InnoDB AUTO_INCREMENT=17 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `recursos_interactivos`
--

LOCK TABLES `recursos_interactivos` WRITE;
/*!40000 ALTER TABLE `recursos_interactivos` DISABLE KEYS */;
INSERT INTO `recursos_interactivos` VALUES (1,'audio_voz:1','audio_especie',NULL,1,'Audio1','cisne_de_cuello_negro.mp3','audio/mpeg','',561974,NULL,1,0,'2026-11-27 01:20:06','2026-11-27 01:20:06',NULL),(2,'audio_canto:1','audio_especie',NULL,1,'canto-1','2-v1-4cd5c05ebd0e7073.mp3','audio/mpeg','',561974,'4cd5c05ebd0e7073533aaec038f14639063e1ffefabb247e9b54cc28213c8f1f',1,1,'2026-11-27 01:42:05','2026-11-27 01:42:05','especies/1/audios/canto/2-v1-4cd5c05ebd0e7073.mp3'),(3,'audio_canto:2','audio_especie',NULL,2,'Canto especie 2','3-v1-42af786e3b3d69cb.mp3','audio/mpeg','',2881527,'42af786e3b3d69cb0a056aff68265b75ed76c25eac747940480fac28edc14e98',1,1,'2026-12-11 16:27:48','2026-12-11 16:27:48','especies/2/audios/canto/3-v1-42af786e3b3d69cb.mp3'),(4,'audio_canto:3','audio_especie',NULL,3,'Canto especie 3','4-v1-6d38965034900ee9.mp3','audio/mpeg','',262917,'6d38965034900ee9d327ef37c4170fca5ad2ab7c01b6098daa4b2514447fbd10',1,1,'2026-12-11 16:27:48','2026-12-11 16:27:48','especies/3/audios/canto/4-v1-6d38965034900ee9.mp3'),(5,'audio_canto:4','audio_especie',NULL,4,'Canto especie 4','5-v1-d8406e6d75e28c8d.wav','audio/wav','',1889716,'d8406e6d75e28c8d9773e93bc0c14ff9b45d01f5b03a851be3441a99dabf9c79',1,1,'2026-12-11 16:27:48','2026-12-11 16:27:48','especies/4/audios/canto/5-v1-d8406e6d75e28c8d.wav'),(6,'audio_canto:5','audio_especie',NULL,5,'Canto especie 5','6-v1-8e88f7d75104d683.mp3','audio/mpeg','',186130,'8e88f7d75104d683260b2153bfc54dc2251eb1b9fb30f2975524d656fb3a3316',1,1,'2026-12-11 16:27:48','2026-12-11 16:27:48','especies/5/audios/canto/6-v1-8e88f7d75104d683.mp3'),(7,'audio_canto:6','audio_especie',NULL,6,'Canto especie 6','7-v1-e3ff22d3d0e62f9a.mp3','audio/mpeg','',1293619,'e3ff22d3d0e62f9a294b71c4773eb64bcb0f57413eb3a213e3ca85ea08829fe6',1,1,'2026-12-11 16:27:48','2026-12-11 16:27:48','especies/6/audios/canto/7-v1-e3ff22d3d0e62f9a.mp3'),(8,'audio_canto:7','audio_especie',NULL,7,'Canto especie 7','8-v1-a17da8ab1d160ed7.mp3','audio/mpeg','',1208491,'a17da8ab1d160ed77c2afb3f93e41d545f33cc5fc30e3c288d5345a486b0c11c',1,1,'2026-12-11 16:27:48','2026-12-11 16:27:48','especies/7/audios/canto/8-v1-a17da8ab1d160ed7.mp3'),(9,'audio_canto:8','audio_especie',NULL,8,'Canto especie 8','9-v1-49677d6e1ebadfde.mp3','audio/mpeg','',487393,'49677d6e1ebadfdee49383e38659d62b27bd35dfb1e775e23268f61ff4b93578',1,1,'2026-12-11 16:27:48','2026-12-11 16:27:48','especies/8/audios/canto/9-v1-49677d6e1ebadfde.mp3'),(10,'audio_canto:9','audio_especie',NULL,9,'Canto especie 9','10-v1-96a627bd297aae9e.mp3','audio/mpeg','',241885,'96a627bd297aae9ef1c3bada1fb51027e02b8862caaad19bf48004b759043cc9',1,1,'2026-12-11 16:27:48','2026-12-11 16:27:48','especies/9/audios/canto/10-v1-96a627bd297aae9e.mp3'),(11,'audio_canto:10','audio_especie',NULL,10,'Canto especie 10','11-v1-83fa86d1a9616641.mp3','audio/mpeg','',1678571,'83fa86d1a961664138e39732bca9c59c6efc600e601baef86176cc4852baf6bb',1,1,'2026-12-11 16:27:48','2026-12-11 16:27:48','especies/10/audios/canto/11-v1-83fa86d1a9616641.mp3'),(12,'audio_canto:11','audio_especie',NULL,11,'Canto especie 11','12-v1-183874a2339709ad.mp3','audio/mpeg','',432160,'183874a2339709ad2390131d49ef90f83cf79b3c343b0d2617adb67511aa2575',1,1,'2026-12-11 16:27:48','2026-12-11 16:27:48','especies/11/audios/canto/12-v1-183874a2339709ad.mp3'),(13,'audio_canto:12','audio_especie',NULL,12,'Canto especie 12','13-v1-1a87927b966512ac.mp3','audio/mpeg','',526856,'1a87927b966512acddad25d8dfe6d5af8a5bbcf008baa4ca397d6f40d24a042a',1,1,'2026-12-11 16:27:48','2026-12-11 16:27:48','especies/12/audios/canto/13-v1-1a87927b966512ac.mp3'),(14,'audio_canto:13','audio_especie',NULL,13,'Canto especie 13','14-v1-a023d7a4de605c3c.wav','audio/wav','',1187358,'a023d7a4de605c3c1efefb1f1e076fbbbbd048690e874dc059ed7d45522bf4ed',1,1,'2026-12-11 16:27:48','2026-12-11 16:27:48','especies/13/audios/canto/14-v1-a023d7a4de605c3c.wav'),(15,'audio_canto:14','audio_especie',NULL,14,'Canto especie 14','15-v1-b045a2d4fe29e5ec.mp3','audio/mpeg','',1101930,'b045a2d4fe29e5ec462c25972e977c7ec368fae912c18a9e4c741a0e980b078b',1,1,'2026-12-11 16:27:48','2026-12-11 16:27:48','especies/14/audios/canto/15-v1-b045a2d4fe29e5ec.mp3'),(16,'audio_canto:15','audio_especie',NULL,15,'Canto especie 15','16-v1-fbfea7b3551b3478.mp3','audio/mpeg','',720546,'fbfea7b3551b34783d9f2fb8dc210adf1b5cfa1a9f4103b4fba21a9c92bedf03',1,1,'2026-12-11 16:27:48','2026-12-11 16:27:48','especies/15/audios/canto/16-v1-fbfea7b3551b3478.mp3');
/*!40000 ALTER TABLE `recursos_interactivos` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `respaldos`
--

DROP TABLE IF EXISTS `respaldos`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `respaldos` (
  `id_respaldo` int NOT NULL AUTO_INCREMENT,
  `fecha_inicio` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `fecha_fin` datetime DEFAULT NULL,
  `tipo` enum('manual','automatico') NOT NULL DEFAULT 'manual',
  `alcance` varchar(30) NOT NULL,
  `archivo` varchar(255) DEFAULT NULL,
  `ruta` varchar(500) DEFAULT NULL,
  `tamano_bytes` bigint DEFAULT NULL,
  `sha256` char(64) DEFAULT NULL,
  `tablas` text,
  `filas_total` int DEFAULT NULL,
  `estado` enum('en_proceso','completado','error','depurado') NOT NULL DEFAULT 'en_proceso',
  `mensaje` varchar(500) DEFAULT NULL,
  `id_usuario` int DEFAULT NULL,
  `usuario` varchar(50) DEFAULT NULL,
  `equipo` varchar(120) DEFAULT NULL,
  PRIMARY KEY (`id_respaldo`),
  KEY `idx_respaldos_fecha` (`fecha_inicio`),
  KEY `idx_respaldos_tipo_estado` (`tipo`,`estado`,`fecha_inicio`),
  KEY `fk_respaldos_usuario` (`id_usuario`),
  CONSTRAINT `fk_respaldos_usuario` FOREIGN KEY (`id_usuario`) REFERENCES `usuarios` (`id_usuario`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;



--
-- Table structure for table `sesiones_ia`
--

DROP TABLE IF EXISTS `sesiones_ia`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `sesiones_ia` (
  `id_sesion` int NOT NULL AUTO_INCREMENT,
  `id_dispositivo` int DEFAULT NULL,
  `fecha_inicio` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `fecha_fin` datetime DEFAULT NULL,
  `estado` enum('activa','finalizada','interrumpida') NOT NULL DEFAULT 'activa',
  `origen` enum('video_pregrabado','camara','manual','otro') NOT NULL DEFAULT 'video_pregrabado',
  `fuente_video` varchar(255) DEFAULT NULL,
  `nombre_modelo` varchar(150) DEFAULT NULL,
  `hash_modelo_sha256` char(64) DEFAULT NULL,
  `duracion_segundos` int unsigned DEFAULT NULL,
  `motivo_finalizacion` varchar(255) DEFAULT NULL,
  `creado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `actualizado_en` datetime DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_sesion`),
  KEY `idx_sesiones_dispositivo_inicio` (`id_dispositivo`,`fecha_inicio`),
  KEY `idx_sesiones_fecha_inicio` (`fecha_inicio`),
  KEY `idx_sesiones_estado` (`estado`),
  CONSTRAINT `fk_sesiones_ia_dispositivo` FOREIGN KEY (`id_dispositivo`) REFERENCES `dispositivos` (`id_dispositivo`) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=58 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;



--
-- Datos de prueba para `sesiones_ia`
--

LOCK TABLES `sesiones_ia` WRITE;
INSERT INTO `sesiones_ia` VALUES (1,1,'2026-10-18 23:40:47','2026-10-18 23:41:24','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',36,'cambio_video','2026-10-18 23:40:47','2026-10-18 23:41:24'),(2,1,'2026-10-19 00:31:19','2026-10-19 00:31:56','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',36,'cambio_video','2026-10-19 00:31:19','2026-10-19 00:31:56'),(3,1,'2026-10-19 00:31:56','2026-10-19 00:32:06','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',9,'cambio_video','2026-10-19 00:31:56','2026-10-19 00:32:06'),(4,1,'2026-10-19 00:32:07','2026-10-19 00:32:07','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',0,'cambio_video','2026-10-19 00:32:07','2026-10-19 00:32:07'),(5,1,'2026-10-19 00:32:09','2026-10-19 00:32:47','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',38,'cambio_video','2026-10-19 00:32:09','2026-10-19 00:32:47'),(6,1,'2026-10-19 00:32:48','2026-10-19 00:33:27','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',39,'cambio_video','2026-10-19 00:32:48','2026-10-19 00:33:27'),(7,1,'2026-10-19 00:33:28','2026-10-19 00:34:06','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',38,'cambio_video','2026-10-19 00:33:28','2026-10-19 00:34:06'),(8,1,'2026-10-19 00:34:07','2026-10-19 00:34:46','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',38,'cambio_video','2026-10-19 00:34:07','2026-10-19 00:34:46'),(9,1,'2026-10-19 00:34:46','2026-10-19 00:35:25','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',39,'cambio_video','2026-10-19 00:34:46','2026-10-19 00:35:25'),(10,1,'2026-10-19 00:35:26','2026-10-19 00:36:05','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',38,'cambio_video','2026-10-19 00:35:26','2026-10-19 00:36:05'),(11,1,'2026-10-19 00:36:06','2026-10-19 00:36:45','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',38,'cambio_video','2026-10-19 00:36:06','2026-10-19 00:36:45'),(12,1,'2026-10-19 00:36:46',NULL,'activa','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',NULL,NULL,'2026-10-19 00:36:46',NULL),(13,1,'2026-10-19 00:37:33','2026-10-19 00:38:09','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',36,'cambio_video','2026-10-19 00:37:33','2026-10-19 00:38:09'),(14,1,'2026-10-19 00:38:10',NULL,'activa','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',NULL,NULL,'2026-10-19 00:38:10',NULL),(15,1,'2026-10-19 00:52:32','2026-10-19 00:52:38','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',5,'cierre_aplicacion','2026-10-19 00:52:32','2026-10-19 00:52:38'),(16,1,'2026-10-21 21:50:55','2026-10-21 21:51:15','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',20,'cambio_video','2026-10-21 21:50:55','2026-10-21 21:51:15'),(17,1,'2026-10-21 21:51:16','2026-10-21 21:51:43','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',27,'cierre_aplicacion','2026-10-21 21:51:16','2026-10-21 21:51:43'),(18,1,'2026-10-22 05:20:05','2026-10-22 05:20:16','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',10,'cambio_video','2026-10-22 05:20:05','2026-10-22 05:20:16'),(19,1,'2026-10-22 05:20:16','2026-10-22 05:20:21','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',4,'cierre_aplicacion','2026-10-22 05:20:16','2026-10-22 05:20:21'),(20,1,'2026-10-23 22:29:25','2026-10-23 22:29:38','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',13,'salida_esc','2026-10-23 22:29:25','2026-10-23 22:29:38'),(21,1,'2026-10-23 22:30:04','2026-10-23 22:30:04','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',0,'salida_esc','2026-10-23 22:30:04','2026-10-23 22:30:04'),(22,1,'2026-10-23 22:30:10','2026-10-23 22:30:54','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',43,'salida_esc','2026-10-23 22:30:10','2026-10-23 22:30:54'),(23,1,'2026-10-24 02:08:53','2026-10-24 02:09:21','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',28,'cambio_video','2026-10-24 02:08:53','2026-10-24 02:09:21'),(24,1,'2026-10-24 07:36:26','2026-10-24 07:37:09','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',43,'salida_esc','2026-10-24 07:36:26','2026-10-24 07:37:09'),(25,1,'2026-10-24 07:41:29','2026-10-24 07:41:29','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',0,'salida_esc','2026-10-24 07:41:29','2026-10-24 07:41:29'),(26,1,'2026-10-24 07:41:44','2026-10-24 07:41:45','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',0,'salida_esc','2026-10-24 07:41:44','2026-10-24 07:41:45'),(27,1,'2026-10-24 08:04:16','2026-10-24 08:06:24','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',129,'salida_esc','2026-10-24 08:04:16','2026-10-24 08:06:24'),(28,1,'2026-10-24 08:13:51','2026-10-24 08:18:12','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',260,'cierre_aplicacion','2026-10-24 08:13:51','2026-10-24 08:18:12'),(29,1,'2026-10-24 08:32:28','2026-10-24 08:32:52','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',23,'salida_esc','2026-10-24 08:32:28','2026-10-24 08:32:52'),(30,1,'2026-10-24 08:56:37','2026-10-24 09:00:36','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',239,'cierre_aplicacion','2026-10-24 08:56:37','2026-10-24 09:00:36'),(31,1,'2026-10-24 09:38:20','2026-10-24 09:39:05','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',44,'salida_esc','2026-10-24 09:38:20','2026-10-24 09:39:05'),(32,1,'2026-10-25 10:01:34','2026-10-25 10:01:42','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',8,'salida_esc','2026-10-25 10:01:34','2026-10-25 10:01:42'),(33,1,'2026-10-25 10:01:45','2026-10-25 10:02:00','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','9a69f6819667715adca798d40125de1dffba471c335a47afb46c7210dfc453c7',14,'salida_esc','2026-10-25 10:01:45','2026-10-25 10:02:00'),(34,1,'2026-11-22 21:02:59','2026-11-22 21:03:36','finalizada','video_pregrabado','Tagua.mp4','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',37,'salida_esc','2026-11-22 21:02:59','2026-11-22 21:03:36'),(35,1,'2026-11-22 21:09:33','2026-11-22 21:15:04','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',330,'salida_esc','2026-11-22 21:09:33','2026-11-22 21:15:04'),(36,1,'2026-11-22 21:27:18',NULL,'activa','video_pregrabado','video-prueba1.mp4','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',NULL,NULL,'2026-11-22 21:27:18',NULL),(37,1,'2026-11-22 21:37:39','2026-11-22 21:37:57','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',17,'salida_esc','2026-11-22 21:37:39','2026-11-22 21:37:57'),(38,1,'2026-11-22 21:38:09','2026-11-22 21:38:23','finalizada','video_pregrabado','Pato_jergon.mp4','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',14,'salida_esc','2026-11-22 21:38:09','2026-11-22 21:38:23'),(39,1,'2026-11-22 21:38:39','2026-11-22 21:38:53','finalizada','video_pregrabado','Gaviota_franklin.mp4','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',14,'salida_esc','2026-11-22 21:38:39','2026-11-22 21:38:53'),(40,1,'2026-11-22 21:39:04','2026-11-22 21:39:14','finalizada','video_pregrabado','Cisne_cuelloNigga.mp4','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',9,'salida_esc','2026-11-22 21:39:04','2026-11-22 21:39:14'),(41,1,'2026-11-22 21:39:26','2026-11-22 21:40:39','finalizada','video_pregrabado','Pato_rana2.mp4','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',73,'salida_esc','2026-11-22 21:39:26','2026-11-22 21:40:39'),(42,1,'2026-11-22 21:40:51','2026-11-22 21:40:55','finalizada','video_pregrabado','Pato_rana1.mp4','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',4,'salida_esc','2026-11-22 21:40:51','2026-11-22 21:40:55'),(43,1,'2026-11-22 21:41:12','2026-11-22 21:41:46','finalizada','video_pregrabado','Pato_rana2.mp4','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',34,'salida_esc','2026-11-22 21:41:12','2026-11-22 21:41:46'),(44,1,'2026-11-22 21:48:06','2026-11-22 21:48:26','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',20,'salida_esc','2026-11-22 21:48:06','2026-11-22 21:48:26'),(45,1,'2026-11-24 04:24:40','2026-11-24 04:24:52','finalizada','video_pregrabado','Cisne_cuelloNigga.mp4','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',11,'salida_esc','2026-11-24 04:24:40','2026-11-24 04:24:52'),(46,1,'2026-11-24 22:39:08','2026-11-24 22:40:52','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',103,'salida_esc','2026-11-24 22:39:08','2026-11-24 22:40:52'),(47,1,'2026-11-25 03:20:18','2026-11-25 03:24:33','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',255,'salida_esc','2026-11-25 03:20:18','2026-11-25 03:24:33'),(48,1,'2026-11-25 05:54:58','2026-11-25 05:57:36','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',158,'salida_esc','2026-11-25 05:54:58','2026-11-25 05:57:36'),(49,1,'2026-11-25 19:47:17','2026-11-25 19:50:25','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',188,'salida_esc','2026-11-25 19:47:17','2026-11-25 19:50:25'),(50,1,'2026-11-25 19:50:34','2026-11-25 19:51:39','finalizada','video_pregrabado','Huala.mp4','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',65,'cierre_aplicacion','2026-11-25 19:50:34','2026-11-25 19:51:39'),(51,1,'2026-11-25 19:52:14','2026-11-25 19:52:29','finalizada','video_pregrabado','Huala.mp4','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',15,'salida_esc','2026-11-25 19:52:14','2026-11-25 19:52:29'),(52,1,'2026-11-25 21:11:08','2026-11-25 21:11:22','finalizada','video_pregrabado','video-prueba1.mp4','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',14,'salida_esc','2026-11-25 21:11:08','2026-11-25 21:11:22'),(53,1,'2026-11-26 21:51:34','2026-11-26 21:55:48','finalizada','video_pregrabado','Pato_rana2.mp4','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',254,'salida_esc','2026-11-26 21:51:34','2026-11-26 21:55:48'),(54,1,'2026-11-27 03:02:29',NULL,'activa','video_pregrabado','video-prueba1.mp4','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',NULL,NULL,'2026-11-27 03:02:29',NULL),(55,1,'2026-12-11 17:27:45','2026-12-11 17:28:41','finalizada','video_pregrabado','Huala.mp4','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',56,'salida_esc','2026-12-11 17:27:45','2026-12-11 17:28:41'),(56,1,'2026-12-12 00:53:21','2026-12-12 00:59:31','finalizada','camara','camara_directa_1','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',369,'salida_esc','2026-12-12 00:53:21','2026-12-12 00:59:31'),(57,1,'2026-12-12 00:59:43','2026-12-12 01:00:34','finalizada','camara','camara_directa_1','best.pt','134accfd72762097ec306d7403a86443be09ab2db6c2a2ad363e9f7488a25cb0',51,'salida_esc','2026-12-12 00:59:43','2026-12-12 01:00:34');
UNLOCK TABLES;

--
-- Table structure for table `solicitudes_eliminacion`
--

DROP TABLE IF EXISTS `solicitudes_eliminacion`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `solicitudes_eliminacion` (
  `id_solicitud` int NOT NULL AUTO_INCREMENT,
  `entidad` enum('especie','categoria','imagen','recurso','pregunta','contenido_juego') NOT NULL,
  `id_registro` bigint unsigned NOT NULL,
  `nombre_registro` varchar(150) NOT NULL,
  `motivo` varchar(500) NOT NULL,
  `estado` enum('pendiente','aprobada','rechazada','cancelada') NOT NULL DEFAULT 'pendiente',
  `estado_anterior` varchar(30) NOT NULL DEFAULT 'activo',
  `visible_anterior` tinyint NOT NULL DEFAULT '1',
  `solicitado_por` int DEFAULT NULL,
  `solicitado_por_usuario` varchar(50) DEFAULT NULL,
  `solicitado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `resuelto_por` int DEFAULT NULL,
  `resuelto_por_usuario` varchar(50) DEFAULT NULL,
  `resuelto_en` datetime DEFAULT NULL,
  `observacion_resolucion` varchar(500) DEFAULT NULL,
  `copia_registro` mediumtext,
  PRIMARY KEY (`id_solicitud`),
  KEY `idx_solicitudes_estado` (`estado`,`solicitado_en`),
  KEY `idx_solicitudes_registro` (`entidad`,`id_registro`),
  KEY `fk_solicitudes_solicitante` (`solicitado_por`),
  KEY `fk_solicitudes_resolutor` (`resuelto_por`),
  CONSTRAINT `fk_solicitudes_resolutor` FOREIGN KEY (`resuelto_por`) REFERENCES `usuarios` (`id_usuario`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `fk_solicitudes_solicitante` FOREIGN KEY (`solicitado_por`) REFERENCES `usuarios` (`id_usuario`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;



--
-- Table structure for table `telemetria_sistemas`
--

DROP TABLE IF EXISTS `telemetria_sistemas`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `telemetria_sistemas` (
  `id_muestra` bigint NOT NULL AUTO_INCREMENT,
  `sistema` enum('vision','interactivo','administrativo') NOT NULL,
  `cpu_pct` decimal(6,2) DEFAULT NULL,
  `ram_mb` decimal(12,2) DEFAULT NULL,
  `gpu_pct` decimal(6,2) DEFAULT NULL,
  `latencia_ms` decimal(12,3) DEFAULT NULL,
  `fps` decimal(9,2) DEFAULT NULL,
  `equipo` varchar(80) DEFAULT NULL,
  `id_dispositivo` int DEFAULT NULL,
  `sistema_operativo` varchar(100) DEFAULT NULL,
  `arquitectura` varchar(32) DEFAULT NULL,
  `nombre_proceso` varchar(150) DEFAULT NULL,
  `version_aplicacion` varchar(60) DEFAULT NULL,
  `modelo_ia_activo` varchar(150) DEFAULT NULL,
  `temperatura_cpu_c` decimal(7,2) DEFAULT NULL,
  `temperatura_gpu_c` decimal(7,2) DEFAULT NULL,
  `memoria_gpu_mb` decimal(12,2) DEFAULT NULL,
  `fecha` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id_muestra`),
  KEY `idx_telemetria_fecha` (`sistema`,`fecha`),
  KEY `idx_telemetria_dispositivo` (`id_dispositivo`,`fecha`),
  CONSTRAINT `fk_telemetria_dispositivo` FOREIGN KEY (`id_dispositivo`) REFERENCES `dispositivos` (`id_dispositivo`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;



--
-- Table structure for table `transferencias_contenido`
--

DROP TABLE IF EXISTS `transferencias_contenido`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `transferencias_contenido` (
  `id_transferencia` bigint unsigned NOT NULL,
  `contenido` mediumblob NOT NULL,
  PRIMARY KEY (`id_transferencia`),
  CONSTRAINT `fk_contenido_transferencia` FOREIGN KEY (`id_transferencia`) REFERENCES `transferencias_recursos` (`id_transferencia`) ON DELETE CASCADE,
  CONSTRAINT `chk_contenido_tamano` CHECK ((length(`contenido`) between 1 and 8388608))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;



--
-- Table structure for table `transferencias_destinos`
--

DROP TABLE IF EXISTS `transferencias_destinos`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `transferencias_destinos` (
  `id_transferencia` bigint unsigned NOT NULL,
  `id_dispositivo` int NOT NULL,
  `estado` enum('pendiente','en_proceso','recibido','aplicado','error','cancelado','expirado') NOT NULL DEFAULT 'pendiente',
  `intentos` int unsigned NOT NULL DEFAULT '0',
  `token_proceso` char(36) CHARACTER SET ascii COLLATE ascii_bin DEFAULT NULL,
  `reserva_hasta` datetime(6) DEFAULT NULL,
  `ultimo_intento_en` datetime(6) DEFAULT NULL,
  `recibido_en` datetime(6) DEFAULT NULL,
  `confirmado_en` datetime(6) DEFAULT NULL,
  `ultimo_error` varchar(500) DEFAULT NULL,
  PRIMARY KEY (`id_transferencia`,`id_dispositivo`),
  KEY `idx_destino_pendiente` (`id_dispositivo`,`estado`,`reserva_hasta`),
  CONSTRAINT `fk_destino_dispositivo` FOREIGN KEY (`id_dispositivo`) REFERENCES `dispositivos` (`id_dispositivo`) ON DELETE RESTRICT,
  CONSTRAINT `fk_destino_transferencia` FOREIGN KEY (`id_transferencia`) REFERENCES `transferencias_recursos` (`id_transferencia`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;



--
-- Table structure for table `transferencias_recursos`
--

DROP TABLE IF EXISTS `transferencias_recursos`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `transferencias_recursos` (
  `id_transferencia` bigint unsigned NOT NULL AUTO_INCREMENT,
  `uuid_solicitud` char(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
  `tipo_recurso` enum('imagen_especie','recurso_interactivo','captura_ia') NOT NULL,
  `id_recurso` bigint unsigned NOT NULL,
  `id_dispositivo_origen` int DEFAULT NULL,
  `operacion` enum('agregar','reemplazar','eliminar','sincronizar') NOT NULL,
  `version_objetivo` int unsigned NOT NULL,
  `ruta_relativa` varchar(500) CHARACTER SET utf8mb4 COLLATE utf8mb4_bin NOT NULL,
  `tipo_mime` varchar(100) DEFAULT NULL,
  `sha256` char(64) CHARACTER SET ascii COLLATE ascii_bin DEFAULT NULL,
  `tamano_bytes` bigint unsigned NOT NULL DEFAULT '0',
  `estado` enum('pendiente','en_proceso','completado','error','cancelado','expirado') NOT NULL DEFAULT 'pendiente',
  `creado_en` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  `actualizado_en` datetime(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6) ON UPDATE CURRENT_TIMESTAMP(6),
  `expira_en` datetime(6) DEFAULT NULL,
  `completado_en` datetime(6) DEFAULT NULL,
  PRIMARY KEY (`id_transferencia`),
  UNIQUE KEY `uq_transferencia_uuid` (`uuid_solicitud`),
  KEY `idx_transferencia_estado_expira` (`estado`,`expira_en`),
  KEY `idx_transferencia_recurso` (`tipo_recurso`,`id_recurso`,`version_objetivo`),
  KEY `fk_transferencia_origen` (`id_dispositivo_origen`),
  CONSTRAINT `fk_transferencia_origen` FOREIGN KEY (`id_dispositivo_origen`) REFERENCES `dispositivos` (`id_dispositivo`) ON DELETE SET NULL,
  CONSTRAINT `chk_transferencia_tamano` CHECK ((((`operacion` = _utf8mb4'eliminar') and (`tamano_bytes` = 0) and (`sha256` is null)) or ((`operacion` <> _utf8mb4'eliminar') and (`tamano_bytes` between 1 and 8388608) and (`sha256` is not null) and (`tipo_mime` is not null)))),
  CONSTRAINT `chk_transferencia_version` CHECK ((`version_objetivo` >= 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;



--
-- Table structure for table `usuarios`
--

DROP TABLE IF EXISTS `usuarios`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `usuarios` (
  `id_usuario` int NOT NULL AUTO_INCREMENT,
  `nombre` varchar(100) NOT NULL,
  `usuario` varchar(50) NOT NULL,
  `password_hash` varchar(255) NOT NULL,
  `rol` enum('admin','obregestor_admin') NOT NULL DEFAULT 'admin',
  `activo` tinyint NOT NULL DEFAULT '1',
  `debe_cambiar_password` tinyint NOT NULL DEFAULT '0',
  `password_temporal_expira` datetime DEFAULT NULL,
  `password_actualizado_en` datetime DEFAULT NULL,
  `eliminado` tinyint NOT NULL DEFAULT '0',
  `eliminado_en` datetime DEFAULT NULL,
  `eliminado_por` int DEFAULT NULL,
  `creado_en` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `actualizado_en` datetime DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP,
  `ultimo_acceso` datetime DEFAULT NULL,
  PRIMARY KEY (`id_usuario`),
  UNIQUE KEY `uq_usuarios_usuario` (`usuario`)
) ENGINE=InnoDB AUTO_INCREMENT=3 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;



--
-- Datos de prueba para `usuarios`
--

LOCK TABLES `usuarios` WRITE;
INSERT INTO `usuarios` VALUES (1,'Guía de prueba','guia.prueba','$2b$12$jm3yNX0z7mXG1/Ru6tMMB.WCQjXux/F5R8yjnUEJEwhQZGLyE8iqq','admin',1,0,NULL,'2026-12-20 23:30:00',0,NULL,NULL,'2026-12-20 23:30:00',NULL,NULL),(2,'Desarrollador de prueba','desarrollador.prueba','$2b$12$tiG.2ikOTHxpotgNCX2rpO5OMnuiJHHehVY3skCR4cxvcO6sIvCFu','obregestor_admin',1,0,NULL,'2026-12-20 23:30:00',0,NULL,NULL,'2026-12-20 23:30:00',NULL,NULL);
UNLOCK TABLES;

--
-- Dumping events for database 'obrevision_db'
--
/*!50106 SET @save_time_zone= @@TIME_ZONE */ ;
/*!50106 DROP EVENT IF EXISTS `ev_expirar_transferencias_captura_ia` */;
DELIMITER ;;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;;
/*!50003 SET character_set_client  = utf8mb4 */ ;;
/*!50003 SET character_set_results = utf8mb4 */ ;;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;;
/*!50003 SET @saved_time_zone      = @@time_zone */ ;;
/*!50003 SET time_zone             = 'SYSTEM' */ ;;
/*!50106 CREATE*/ /*!50106 EVENT `ev_expirar_transferencias_captura_ia` ON SCHEDULE EVERY 5 MINUTE STARTS '2026-11-25 19:45:11' ON COMPLETION NOT PRESERVE ENABLE DO BEGIN
  UPDATE transferencias_recursos t JOIN (
    SELECT id_transferencia FROM transferencias_destinos GROUP BY id_transferencia
    HAVING COUNT(*)=SUM(estado='aplicado')
  ) confirmadas USING(id_transferencia)
    SET t.estado='completado',t.completado_en=NOW(6)
    WHERE t.tipo_recurso='captura_ia' AND t.expira_en>NOW(6)
      AND t.estado IN ('pendiente','en_proceso');
  UPDATE transferencias_recursos SET estado='expirado'
    WHERE tipo_recurso='captura_ia' AND expira_en <= NOW(6)
      AND estado IN ('pendiente','en_proceso','error');
  UPDATE transferencias_destinos d JOIN transferencias_recursos t USING(id_transferencia)
    SET d.estado='expirado',d.token_proceso=NULL,d.reserva_hasta=NULL
    WHERE t.tipo_recurso='captura_ia' AND t.estado='expirado'
      AND d.estado IN ('pendiente','en_proceso','recibido','error');
  DELETE c FROM transferencias_contenido c JOIN transferencias_recursos t USING(id_transferencia)
    WHERE t.tipo_recurso='captura_ia' AND t.estado IN ('expirado','cancelado','completado');
END */ ;;
/*!50003 SET time_zone             = @saved_time_zone */ ;;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;;
/*!50003 SET character_set_client  = @saved_cs_client */ ;;
/*!50003 SET character_set_results = @saved_cs_results */ ;;
/*!50003 SET collation_connection  = @saved_col_connection */ ;;
/*!50106 DROP EVENT IF EXISTS `ev_limpiar_avistamientos_recientes` */;;
DELIMITER ;;
/*!50003 SET @saved_cs_client      = @@character_set_client */ ;;
/*!50003 SET @saved_cs_results     = @@character_set_results */ ;;
/*!50003 SET @saved_col_connection = @@collation_connection */ ;;
/*!50003 SET character_set_client  = utf8mb4 */ ;;
/*!50003 SET character_set_results = utf8mb4 */ ;;
/*!50003 SET collation_connection  = utf8mb4_0900_ai_ci */ ;;
/*!50003 SET @saved_sql_mode       = @@sql_mode */ ;;
/*!50003 SET sql_mode              = 'ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION' */ ;;
/*!50003 SET @saved_time_zone      = @@time_zone */ ;;
/*!50003 SET time_zone             = 'SYSTEM' */ ;;
/*!50106 CREATE*/ /*!50106 EVENT `ev_limpiar_avistamientos_recientes` ON SCHEDULE EVERY 5 MINUTE STARTS '2026-10-18 03:20:40' ON COMPLETION PRESERVE ENABLE DO DELETE FROM obrevision_db.avistamientos_recientes
    WHERE expira_en IS NOT NULL
      AND expira_en <= NOW() */ ;;
/*!50003 SET time_zone             = @saved_time_zone */ ;;
/*!50003 SET sql_mode              = @saved_sql_mode */ ;;
/*!50003 SET character_set_client  = @saved_cs_client */ ;;
/*!50003 SET character_set_results = @saved_cs_results */ ;;
/*!50003 SET collation_connection  = @saved_col_connection */ ;;
DELIMITER ;
/*!50106 SET TIME_ZONE= @save_time_zone */ ;

--
-- Dumping routines for database 'obrevision_db'
--
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2026-12-12  2:47:45
