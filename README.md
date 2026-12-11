# Ares Devtool (ares)

Shortcuts del día a día para Git Bash (comandos `gfp`, `gcp`, `gsync`, etc.).
Parte del ecosistema `Odin/Horus/Ares`: los runtimes base se gestionan con [Odin](https://github.com/x-aolivares/odin-devtool) (source of truth).

## Instalación (bootstrap)

Instala/clona el proyecto y deja listo el toolchain completo (idempotente). Requiere **Git** y, en Windows, **Git Bash** (o MSYS2/UCRT64).

```bash
bash <(curl -fsSL --ssl-no-revoke https://raw.githubusercontent.com/x-aolivares/ares-devtool/master/install.sh)
```

- Si lo ejecutás desde una carpeta (ej. `C:/Development/tools`) clona el repo ahí (`./ares-devtool`) e instala.
- Si lo ejecutás dentro de un repo ya clonado, no clona nada: solo instala/actualiza (`bash install.sh`).
- `curl ... | bash` también funciona, pero no puede recargar la shell actual automáticamente (luego hacé `source ~/.bashrc` o `eval "$(ares setup)"`).

Ver [Qué instala el bootstrap](#qué-instala-el-bootstrap) y [Configuración](#configuración).

### Instalación manual (dev)

```bash
pip install -e .
eval "$(ares setup)"
```

## Desinstalación

```bash
bash <(curl -fsSL --ssl-no-revoke https://raw.githubusercontent.com/x-aolivares/ares-devtool/master/uninstall.sh)
```

- Si lo ejecutás desde fuera del repo, desinstala todo y elimina el repo clonado en esa ruta.
- Si lo ejecutás dentro del repo (`bash uninstall.sh`), desinstala todo lo gestionado pero **no elimina el código fuente** (para poder reinstalar sin volver a GitHub).

Deshace: el paquete Python, la integración de shell (bloque en `~/.bashrc`/`~/.bash_profile` y `~/.config/ares/shortcuts.sh`) y el registro de consumidor en Odin (el GC borra solo lo que nadie más usa). El equivalente manual, sin borrar la carpeta, sigue siendo `eval "$(ares teardown)"` + `pip uninstall ares-devtool` + el `--release` de Odin de arriba.

## Qué instala el bootstrap

`install.sh` hace dos cosas:

1. **Python** — asegura el runtime necesario vía **Odin** (`--service ares-devtool --need python`), en `~/.odin/tools/python` (registrado como consumidor de Ares).
2. **Backend** — instala el paquete en modo editable (`pip install -e .`), que deja el comando `ares` disponible.

> Odin instala runtimes en `~/.odin/tools` y registra el consumidor. Si otro devtool usa la misma dependencia, no se borra al desinstalar Ares.

## Configuración

La configuración vive en el `.env` del repo (ver `.env.example`): rutas de workspaces y worktrees, properties de versión de los `pom.xml`, etc. `ares setup` deja la integración de shell lista:

1. escribe `~/.config/ares/shortcuts.sh` (los aliases)
2. deja un bloque idempotente en `~/.bashrc` que agrega `Scripts/` al PATH y sourcea ese archivo
3. asegura que `~/.bash_profile` cargue `~/.bashrc` (Git Bash arranca como *login shell*, si no, el bloque nunca corre)

Como un proceso hijo no puede cambiar el entorno de su shell madre, el paso 3 se
aplica con `eval "$(...)"`: el stdout de `ares setup` es código shell, y toda
salida humana va a stderr. Si lo corrés a pelo (sin `eval`), te imprime el
comando exacto que tenés que correr.

## Actualizar

Después de cada cambio/commit:

```bash
git pull
pip install -e .
eval "$(ares setup)"        # solo si cambió la integración de shell
```

## Comandos

### Git

```bash
gfp                     # git fetch --prune + git pull (rama actual)
gfp develop             # git pull origin develop (sin tocar tu rama)
gfp develop --checkout  # fetch + checkout develop + pull

gcp develop abc123      # fetch + checkout + pull --rebase + cherry-pick -x
gcp develop abc123 def  # varios commits
gcp develop abc123 --no-pull

gco develop             # git checkout
gco develop -b          # git checkout -b
gsync                   # fetch --prune + pull --rebase
gs                      # git status -sb
gl                      # git log --oneline -n 10
gl 30                   # -n 30

ggl 5                   # git log --stat de los últimos 5
odin open ares          # ir al repo de Ares (vía Odín)
```

Todos funcionan igual con el prefijo (`ares gfp develop`): el alias es un wrapper
de una línea, así que no hay forma de que diverjan.

### Worktrees

#### Worktrees por historia

Un worktree se crea en `<WORKTREES_PATH>/<rama>/<proyecto>`, así que una misma
historia puede tener varios proyectos adentro.

```bash
gaw feature/X                 # crea el worktree desde la rama actual
gaw feature/X develop         # ... desde origin/develop
gaw rm TASK-3250               # borra TODOS los proyectos de la historia
gaw rm TASK-3250 --dry-run     # muestra qué borraría, sin tocar nada
gaw rm TASK-3250 --force       # fuerza worktrees con cambios sin commitear
```

- `WORKTREE_PATH` (en `.env` o variable de entorno) default:
  `C:/Development/worktrees` en Windows, `~/worktrees` en Linux/macOS.
- La historia se resuelve por sufijo: `TASK-3250` encuentra `feature/TASK-3250`.
  Si hay más de una coincidencia, pide la ruta exacta.
- `rm` es palabra reservada (no podés crear una rama llamada así).
- `gaw rm` no borra ramas git: solo worktrees y las carpetas que quedan vacías.

#### Worktrees de todos los repos

```bash
gaw-all --work-branch feature/X                 # todos los repos
gaw-all transaction- --work-branch feature/X
gaw-all transaction- --work-branch feature/X --release-branch release/1.0
gaw-all transaction- --work-branch feature/X --from /c/Development/workspaces --dry-run
```

Busca en `WORKSPACE_PATH` (o `--from`) las carpetas que matcheen el patrón y crea
`<WORKTREE_PATH>/<rama>/<proyecto>` en cada repo. Si omitís el patrón, aplica a
todos los repos git. Si la rama release no existe en `origin`, usa
`--default-branch` (default: `master`). Una carpeta que ya existe y no es un
worktree se rechaza salvo que pases `--force`.

#### Sincronizar todos los repos

```bash
gsync-all                                          # todos los repos
gsync-all my-service-                              # solo los que matcheen el patron
gsync-all my-service- --update-from performance/upgrade
gsync-all my-service- --work-branch wb/TASK-1
gsync-all my-service- --resolve-stash theirs --abort-on-conflict
```

Para cada repo: `git fetch --prune`, cambia (o crea) la rama de trabajo si la
pediste, guarda cambios en stash, fusiona la rama remota y restaura el stash.
Si hay conflictos, el merge queda sin resolver para que lo arregles a mano
(salvo `--abort-on-conflict`). El log queda en `<root>/sync-all.log`.

### Maven

#### Actualizar versiones de los pom.xml

```bash
mbump transaction- --version 2.0.0
mbump "interbanking-" --version 2.0.0 --java-version 25
mbump "interbanking-" --dry-run
```

`mbump` solo toca los poms: properties de versión, `java.version` y
`maven.compiler.*`, el `<parent>` interno y la versión propia del proyecto.
Preserva comentarios y formato, y no compila nada. Si un pom falla, sigue con
los demás y devuelve exit 1.

Las properties de versión se configuran en el `.env` con
`POM_VERSION_PROPERTIES` (separadas por comas o espacios). Es la única fuente de
verdad: si no está definido, `mbump` falla.

#### Compilar e instalar con Maven

```bash
mbuild transaction-
mbuild transaction- --tests          # sin -DskipTests
mbuild transaction- --keep-going     # no corta si un módulo falla
mbuild transaction- --dry-run        # muestra los comandos, no ejecuta
```

`mbuild` no modifica poms: solo ejecuta `mvn clean install -DskipTests` (o sin
`-DskipTests` con `--tests`). Ordena primero los módulos core (`dependencies`,
`library`, `parent`, `cross-model-json`, `model-domain`) y después el resto. Si
un módulo falla, corta salvo `--keep-going`.

#### Flujo completo: bump + build

```bash
cd /c/Development/workspaces
mbump "interbanking-" --version 2.0.0 && mbuild "interbanking-"
```

Son comandos independientes a propósito: `mbump` no compila y `mbuild` no cambia
versiones. El `&&` hace que el build solo corra si el bump terminó bien.

### Apps Spring Boot

```bash
mrun                              # todas las apps del root
mrun transaction-                 # solo las que matcheen
mrun transaction- --timeout 600  # timeout por app, desde su lanzamiento
mrun transaction- --profile local
mstop                             # detiene todas
mstop transaction-                # solo las que matcheen
mstatus                           # qué quedó corriendo
```

Las apps se lanzan con `mvn spring-boot:run` en segundo plano y los logs van a
`<root>/.run-apps` (o `RUN_APPS_LOG_DIR`/`--logs`). El estado se guarda en
`~/.config/ares/run-apps.json`, así que `mstop`/`mstatus` funcionan desde
cualquier carpeta. Además del estado, se buscan procesos Java cuyo
`multiModuleProjectDirectory` apunte al proyecto.

Al terminar, `mrun` muestra cuánto tardó cada app y el tiempo total:

```text
  ✔ OK      transaction-api  (puerto 8505 · 42.3s)
  ⏱️  Tiempo total: 43.1s
```

#### Ajustes locales de prueba (mlocal)

```bash
cd /c/Development/worktrees/<rama>
mlocal --dry-run                     # muestra cada cambio, sin tocar nada
mlocal                               # aplica a todos los proyectos con pom.xml
mlocal commercial                    # solo los que matcheen
mlocal --only hosts,aws              # solo esos pasos
mlocal --skip password               # todos menos ese paso
mlocal --only ide --debug-port 6000   # solo las configs de IntelliJ, puertos desde 6000
mlocal -C /c/Development/worktrees/<rama>   # directorio base (default: el actual)
mlocal --version 13.1.1              # version del <parent> (default: workspace)
mlocal --revert                      # restaura los originales
mlocal --revert --force              # restaura aunque hayas editado despues
```

Pasos, cada uno toca solo sus claves y es idempotente:

| Paso | Que hace |
|---|---|
| `profile` | descomenta `spring.profiles.active` (valor de `SPRING_PROFILES_ACTIVE`, default `dev`) en `application.properties` |
| `parent` | `<parent>` interno del `pom.xml` en `--version` (default `workspace`); no toca el parent de Spring Boot |
| `port` | `server.port=${<service_port>}` leido de `.circleci/parameters.json` |
| `db` | URLs `jdbc:mysql://localhost:<n>/` al 3306 y `datasource.username/password=root`; solo si el dev tiene jdbc local |
| `password` | `setPassword(getSecretPassword())` -> `setPassword(dataSourcePassword)` en las clases de BD (todas las conexiones) |
| `aws` | `aws.region` (valor de `AWS_REGION`, default `us-west-1`) y `aws.parameter-store.enable=true` |
| `hosts` | hosts de servicios externos a `https://localhost` y puertos `${/config/.../port}` |
| `ide` | crea en `.idea/runConfigurations` una config Remote JVM Debug por app (`debug-<servicio>`) y un Compound `debug-all`, con los mismos puertos que `mrun --debug` (alfabetico desde `--debug-port`, default 5005). Usa el modulo del servicio si existe en `modules.xml`, si no el primero. No toca otras configs. `--revert` borra las que creo (o restaura las que pisó) |

`hosts` copia del `application.properties` base el valor `${var}:${/config/.../port}` de
la misma clave. Si el base trae un puerto literal, lo traduce con un mapa de puertos
conocidos (`DEFAULT_PORT_KEYS` en `core/local.py`); se puede ampliar en el `.env`:

```
LOCAL_PORT_KEYS=8402=/config/backend/commerce-profile/application/port;9000=/config/backend/x/application/port
```

Un puerto literal sin clave se deja como esta y se avisa. No toca las claves que
terminan en `.source` ni las que contienen `cloud-event` (identifican al propio servicio).

Los finales de linea (CRLF/LF) de cada archivo se conservan. Los originales se guardan en
`~/.config/ares/mlocal-state.json`; `--revert` no pisa un archivo que cambio despues de
`mlocal` salvo que pases `--force`. Nada se commitea.

#### Debug de varias apps en IntelliJ

`mrun --debug` levanta cada app con un puerto JDWP distinto:

```bash
mstop interbanking          # si ya estaban corriendo sin debug
mrun interbanking --debug
mrun interbanking --debug --debug-port 6000   # primer puerto JDWP
mrun --debug --devtools --fast               # recarga en caliente (ver mas abajo)
mrun "record-ledger$" --reload               # relanza con la config de su ultimo mrun
```

Al terminar muestra los puertos para adjuntar:

```text
🐞 Debug en IntelliJ (Run > Edit Configurations > Remote JVM Debug):
  transaction-interbanking: localhost:5005
  transaction-interbanking-router: localhost:5006
  transaction-refund-interbanking: localhost:5007
  transaction-refund-interbanking-router: localhost:5008
```

En IntelliJ:

1. `Run > Edit Configurations`.
2. `+ > Remote JVM Debug`.
3. Host `localhost`, Port `5005` (uno por app).
4. Podés agruparlas en una `Compound` para adjuntar todas con un click.

`mrun <patron> --reload` detiene la app (si esta corriendo) y la relanza con las mismas
opciones de su ultimo `mrun`: `--debug` y su puerto exacto, `--devtools`, `--fast` y
`--profile`. Las opciones se guardan en `~/.config/ares/run-apps.json` (`launches`) y
sobreviven a `mstop`. Con `--reload` esas flags se ignoran; una app que nunca se lanzo con
`mrun` se omite con aviso. Usa `$` al final del patron para no matchear otros repos.
Las apps arrancan con `suspend=n`, así que no esperan al IDE. Los breakpoints
funcionan en cuanto IntelliJ se adjunta. `mstatus` también muestra el puerto de
debug de cada app.

#### Recarga en caliente (mrun --devtools + mcompile)

Para probar un cambio sin reconstruir con Maven cada app:

```bash
mrun --debug --devtools --fast       # una sola vez
# ... editas codigo ...
mcompile                             # compila solo los modulos con cambios
```

- `--devtools` agrega `spring-boot-devtools` al classpath de arranque
  (`-Dspring-boot.run.additional-classpath-elements`), **sin tocar ningun pom**.
  El jar se busca en `~/.m2` y, si falta, se baja con `mvn dependency:get`.
  La version se deduce de la cadena de `<parent>` (spring-boot-starter-parent).
  Ademas:
  - Puede agregar `~/.config/ares/devtools-classpath` con un `META-INF/spring-devtools.properties`
    (`restart.include`) para meter jars de librerias compartidas (ej. `/com/myorg/.+\.jar`) en el
    classloader de reinicio. Sin esto, los `@Configuration` de una libreria compartida
    (ej. `ProviderConfig` con `@RefreshScope`) pueden quedar sin inyectar y la app no arranca (NPE).
    Se configura con `DTC_DEVTOOLS_RESTART_INCLUDE` (por defecto desactivado).
  - Usa un archivo disparador (`spring.devtools.restart.trigger-file=.reloadtrigger`): la app
    solo reinicia cuando `mcompile` termina de compilar, una sola vez. Sin el disparador,
    Maven escribe en tandas y devtools reinicia dos veces.
  - En Boot 3 o anterior desactiva LiveReload (`SPRING_DEVTOOLS_LIVERELOAD_ENABLED=false`)
    para que varias apps no se peleen el puerto 35729. En Boot 4 ya viene apagado y la
    propiedad esta deprecada, asi que no se setea.
- `--fast` pasa `-Dmaven.test.skip=true -Djacoco.skip=true` a Maven: `spring-boot:run`
  compila tambien los tests y prepara jacoco, y eso alarga el arranque.
- `mcompile [patron]` ejecuta `mvn -q compile` solo en las apps cuyas fuentes
  (`src/main` y `pom.xml`) son mas nuevas que `target/classes`, y despues toca el
  disparador. Devtools reinicia **solo esa app**; las demas siguen arriba.
  Medido en `fix-ledger-multiorder`: payment-router 24s (12s compilar + 9s reinicio),
  commercial 48s (su arranque de Spring es de ~29s), contra 2-5 min de un `mrun` completo.
  Solo funciona con apps levantadas con `mrun --devtools` (el disparador se lee al arrancar).
  Si IntelliJ ya compilo la clase en `target/classes` (Ctrl+Shift+F9), `mcompile` no tiene
  nada que compilar pero igual toca el disparador para que devtools reinicie la app: detecta
  que `target/classes` cambio despues del ultimo reinicio.
  `--all` fuerza todas las que matcheen, `--keep-going` sigue si una falla,
  `--dry-run` muestra que compilaria.
- Se combina con `--debug`: el debugger sigue adjunto tras el reinicio.

| Cambio | Que hacer |
|---|---|
| Cuerpo de un metodo | hot swap desde IntelliJ (`Build > Recompile`); no reinicia nada |
| Clases, campos, beans, `application*.properties` | `mcompile` (devtools reinicia la app) |
| Libreria compartida (jar) | `mbuild` de la libreria y reiniciar las apps que la usan |
| Archivos borrados | `mcompile --all` |

Limites: un reinicio recrea el contexto de Spring (consumidores Kafka, pools de
Hikari) y se pierde una transaccion que estuviera a medio procesar. `mcompile` no
detecta archivos borrados. Si no se puede deducir la version de Spring Boot,
define `DTC_DEVTOOLS_VERSION` (ej: `4.2.0`); `DTC_M2_REPO` cambia la ruta del repo local.

#### Flujo de trabajo local (de punta a punta)

Todo se corre desde la carpeta del worktree (`cd /c/Development/worktrees/<rama>`).

**1. Preparar (una vez por worktree)**

```bash
mlocal --dry-run     # revisa que va a cambiar
mlocal               # ajustes locales + configs de debug de IntelliJ
```

**2. Antes de levantar:** tuneles/VPN necesarios abiertos, Kafka en `localhost:9092`
y MySQL en `3306` (`root/root`).

**3. Levantar (una vez por sesion)**

```bash
mrun --debug --devtools --fast
mstatus              # confirma puertos de app y de debug
```

No uses un `--timeout` corto la primera vez: el tiempo de compilacion entra en el conteo.
En IntelliJ ejecuta `debug-all` en modo Debug.

**4. Probar un cambio**

| Que cambiaste | Que hacer | Tiempo aprox. |
|---|---|---|
| Solo el cuerpo de un metodo | IntelliJ: `Build > Recompile` (Ctrl+Shift+F9) y "Reload changed classes" | segundos, no reinicia |
| Clases, campos, beans, anotaciones (`@Query`, `@Value`...), `application*.properties` | `mcompile` | 20-50s, solo esa app |
| Archivos borrados o renombrados | `mcompile --all <servicio>` | igual |
| Libreria compartida (jar) | `mbuild <libreria>` y luego `mrun <servicios> --reload` | minutos |
| `pom.xml` (dependencias) | `mrun "<servicio>$" --reload` | ~30s-1 min |

El hot swap solo reemplaza el codigo de los metodos. Lo que Spring lee al arrancar (por
ejemplo el texto de un `@Query`, un `@Value` o la definicion de un bean) sigue igual hasta
reiniciar: despues de recompilar en IntelliJ, corre `mcompile` para que devtools reinicie.

Una transaccion a medio procesar se pierde al reiniciar. Espera `Started Application`
en `.run-apps/<servicio>.log` antes de volver a disparar el flujo.

**5. Al terminar**

```bash
mstop
mlocal --revert      # deja los repos como estaban; SIEMPRE antes de commitear
```

`mlocal --revert` evita subir el perfil `dev` activo, el parent `workspace`, las credenciales
`root` y el cambio de `getSecretPassword`. Si editaste un archivo despues de `mlocal`, lo
omite y avisa; revisa su diff antes de usar `--force`, que restaura el original y descarta
tus ediciones en ese archivo.

### Utilidades

#### Ver un Markdown en el navegador (mdopen)

```bash
mdopen                 # ./README.md; si no hay, el README de ares
mdopen docs/guia.md    # un archivo concreto
mdopen --ares           # el README de ares, desde cualquier carpeta
mdopen --no-open       # solo genera el HTML e imprime la ruta
```

Renderiza el `.md` a HTML (tablas, bloques de codigo, anclas en los titulos, tema
claro/oscuro segun el sistema) y lo abre con el navegador por defecto. El HTML queda en
`~/.config/ares/md-preview/`; los links e imagenes relativos apuntan a la carpeta del `.md`.
El HTML crudo dentro del Markdown se escapa. Para ver cambios, vuelve a correr `mdopen` y
recarga la pestana.

| | |
|---|---|
| `ares setup` | instala integración (ver arriba) |
| `ares-reload` | regenera aliases y los recarga en la terminal |
| `ares new <nombre>` | crea un comando nuevo |
| `ares list [--all]` | qué shortcuts hay |
| `ares doctor` | diagnóstico: git, PATH, bloque, archivo |
| `ares teardown` | desinstala todo (`eval "$(ares teardown)"` limpia la sesión) |
| `gaw-all` | crea worktrees de todos los repos que matcheen un patrón |
| `gsync-all` | sincroniza todos los repos que matcheen un patrón |
| `mbump` | actualiza versiones y properties de los `pom.xml` |
| `mbuild` | `mvn clean install` en orden de dependencia |
| `mrun` / `mstop` | levanta / detiene apps Spring Boot con Maven |
| `mstatus` | muestra las apps levantadas por `ares` |
| `mlocal` | aplica / revierte los ajustes locales de prueba |
| `mcompile` | compila solo los modulos con cambios; con `mrun --devtools` reinicia esas apps |
| `mdopen` | abre un Markdown renderizado en el navegador |

En todos los comandos masivos, si omitís el patrón se aplica a todos los
proyectos del scope correspondiente: repos git, repos con `pom.xml` o apps
Spring Boot.

## Crear un comando nuevo

```bash
ares new gdeploy
# → creado commands/gdeploy.py
# escribí ahí y corré:
ares-reload
gdeploy
```

El archivo que te deja es este:

```python
"""gdeploy — descripción corta."""

from ..registry import command
# from ..params import branch, checkout

@command(
    "gdeploy",
    "Qué hace (aparece en `ares list` y en `ares --help`)",
    # args=[branch],
)
def gdeploy(a) -> int:
    print("TODO: implementar gdeploy")
    return 1
```

No hay que tocar `pyproject.toml`, ni `cli.py`, ni el `.bashrc`. Los módulos de
`commands/` se importan solos.

### Dos tipos de comando

| | `@command(...)` | `shell(...)` |
|---|---|---|
| Lógica en | Python (proceso hijo) | bash (la misma shell) |
| Para | git, flags, validación, mensajes | `cd`, `export`, `source` |
| Se invoca como | `ares foo` y alias `foo` | solo alias `foo` |

```python
# commands/nav.py — un proceso hijo no le puede hacer cd a tu terminal
shell(
    "ggl",
    "git log con diff de archivos",
    bash='git log --stat --oneline -n "${1:-10}"',
)
```

> Ir al repo de un proyecto (cd real) lo hace `odin open <proyecto>`, no Ares.

Argumentos compartidos viven en `params.py` (`branch`, `target_branch`, `create`,
`checkout`, `remote`, `commits`, `no_pull`, `limit`) y se reutilizan con
`args=[branch, checkout]`.

## Estructura

```
src/ares_devtool/
├── registry.py        # @command y shell(): un comando = un bloque
├── params.py          # argumentos reutilizables
├── git.py             # helpers: git(), must(), current_branch()
├── cli.py             # el dispatcher ares (armado desde el registro)
├── scaffold.py        # ares new
├── config.py          # rutas, .env y settings compartidos
├── core/              # librería de los comandos masivos
│   ├── repos.py       # descubrir repos por patrón
│   ├── pom.py         # editar pom.xml sin perder formato
│   ├── maven.py       # orden de módulos y entorno Java/Maven
│   ├── apps.py        # arranque/parada de apps Spring Boot y opciones de lanzamiento (--reload)
│   ├── local.py       # pasos de mlocal, configs de IntelliJ, estado y revert
│   ├── hotreload.py   # devtools: version de Boot, jar, classpath de reinicio y disparador
│   └── report.py      # resultados por proyecto y resumen
├── shell/
│   ├── block.py       # bloque idempotente con marcadores >>> ares >>>
│   ├── generate.py    # escribe ~/.config/ares/shortcuts.sh (100% derivado)
│   └── install.py     # setup / reload / teardown
└── commands/          # acá vive todo lo tuyo
    ├── git.py         # gfp, gcp, gco, gsync, gs, gl
    ├── worktree.py    # gaw: crear y limpiar worktrees por historia
    ├── workspace.py   # gaw-all, gsync-all
    ├── build.py       # mbump, mbuild
    ├── services.py    # mrun (--debug, --devtools, --fast, --reload), mstop, mstatus
    ├── local.py       # mlocal
    ├── mcompile.py    # mcompile
    ├── mdopen.py      # mdopen
    ├── nav.py         # ggl (nativo de shell)
    └── admin.py       # setup, new, list, doctor...
```

## Flujo de ramas

Sin rama `development` (eliminada): todo nace de `master`. `release/<CODIGO>` y
`feature/<CODIGO>-<descripcion>` nacen de `master`; el PR de una feature va a
**su** release y el de la release solo a `master` (merge commit). Lo valida
`.github/workflows/validation-for-the-branch-workflow.yml`.

## Requisitos

- Python >= 3.14 (gestionado por [Odin](https://github.com/x-aolivares/odin-devtool) vía `install.sh`)
- git
- Maven (`mvn`) solo para `mbuild`, `mrun`, `mstop` y `mcompile`
- Dependencias Python (`docs/requirements.txt`): `python-dotenv` y `markdown-it-py` (para `mdopen`)
- Git Bash (probado en Windows; el bloque de `.bashrc` funciona igual en Linux/macOS)
