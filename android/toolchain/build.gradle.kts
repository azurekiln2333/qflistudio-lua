import com.android.build.api.artifact.SingleArtifact
import groovy.json.JsonOutput
import groovy.json.JsonSlurper
import org.gradle.api.DefaultTask
import org.gradle.api.GradleException
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputDirectory
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.OutputDirectory
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction
import org.gradle.util.GradleVersion
import org.gradle.work.DisableCachingByDefault
import java.io.File
import java.io.InputStream
import java.nio.charset.StandardCharsets
import java.nio.file.Files
import java.nio.file.LinkOption
import java.security.MessageDigest
import java.util.Collections
import java.util.zip.ZipFile

plugins {
    id("com.android.application")
}

// This project never evaluates the parent Flutter settings or application.
check(rootProject.projectDir == projectDir) {
    "Build this isolated project with --project-dir android/toolchain"
}
check(GradleVersion.current().version == "8.14") {
    "The toolchain producer requires the reviewed Gradle 8.14 provision"
}

object ToolchainSource {
    const val packageName = "com.azurekiln.qfli.script.toolchain"
    const val protocol = "qfli-toolchain/1"
    val abis = listOf("arm64-v8a", "x86_64")
    val nativeKinds = sortedMapOf(
        "libqfli_lua.so" to "shared",
        "libqfli_toolchain.so" to "pie",
    )

    fun sha256(input: InputStream): String = input.use { stream ->
        val digest = MessageDigest.getInstance("SHA-256")
        val buffer = ByteArray(65536)
        while (true) {
            val count = stream.read(buffer)
            if (count < 0) break
            digest.update(buffer, 0, count)
        }
        digest.digest().joinToString("") { "%02x".format(it.toInt() and 0xff) }
    }

    fun canonicalValue(value: Any?): Any? = when (value) {
        is Map<*, *> -> value.entries.associate { (key, child) ->
            check(key is String && key.all { it.code in 0x20..0x7e }) {
                "This Lua capability input requires printable ASCII object keys"
            }
            key to canonicalValue(child)
        }.toSortedMap()
        is List<*> -> value.map(::canonicalValue)
        is String -> value.also {
            check(it.all { character -> character.code in 0x20..0x7e }) {
                "This Lua capability input requires printable ASCII strings"
            }
        }
        is Int, is Long, is Boolean, null -> value
        else -> throw GradleException("Unsupported value in Lua capability input")
    }

    fun json(value: Any?): String = JsonOutput.toJson(canonicalValue(value))

    fun objectValue(value: Any?, label: String): Map<*, *> =
        value as? Map<*, *> ?: throw GradleException("$label must be an object")

    fun capabilities(file: File): Map<*, *> {
        val bytes = file.readBytes()
        check(bytes.size <= 16384) { "Capability input exceeds 16 KiB" }
        val text = String(bytes, StandardCharsets.UTF_8)
        val document = objectValue(JsonSlurper().parseText(text), "Capabilities")
        // A narrow preflight for this ASCII Lua input, not a replacement Core codec.
        // Exact comparison also rejects whitespace, duplicate keys and comments.
        check(json(document) == text) { "Capability input must have canonical bytes" }
        check(document.keys == setOf("schema", "protocol", "revision", "language", "languages", "platforms")) {
            "Unexpected capability document keys"
        }
        check(document["schema"] == 1 && document["protocol"] == protocol)
        val revision = document["revision"] as? Int
        check(revision != null && revision > 0) { "Invalid capability revision" }
        check(document["language"] == "lua" && document["languages"] == listOf("lua"))
        val platforms = objectValue(document["platforms"], "Platforms")
        check(platforms.keys == setOf("android", "ohos"))
        val android = objectValue(platforms["android"], "Android profile")
        check(android.keys == setOf("actions", "commands", "delivery", "presentation", "nestedPath"))
        check(android["commands"] == emptyMap<String, String>() && android["nestedPath"] == false) {
            "No ordinary CLI or nested PATH adapter is included in this chunk"
        }
        check(android["presentation"] == "caller")
        val actions = android["actions"] as? List<*>
            ?: throw GradleException("Android actions must be an array")
        val names = actions.map { value ->
            val action = objectValue(value, "Action")
            check(action.keys == setOf("acceptedExtensions", "action", "commands", "engine", "inputs", "languages", "mode", "outputs", "stdinPolicy"))
            check(action["languages"] == listOf("lua") && action["engine"] == "lua-5.4.8")
            check(action["commands"] == emptyList<String>())
            when (action["action"]) {
                "compile" -> {
                    check(action["acceptedExtensions"] == listOf(".lua"))
                    check(action["inputs"] == listOf("source") && action["outputs"] == listOf("lua-bytecode"))
                    check(action["mode"] == "artifact" && action["stdinPolicy"] == "none")
                }
                "run" -> {
                    check(action["acceptedExtensions"] == listOf(".lua", ".luac"))
                    check(action["inputs"] == listOf("source", "lua-bytecode") && action["outputs"] == emptyList<String>())
                    check(action["mode"] == "vm")
                    check(action["stdinPolicy"] == "request-preferred-project-input-file-fallback")
                }
                else -> throw GradleException("Only the assigned Lua compile/run candidates are allowed")
            }
            action["action"] as String
        }
        check(names.size == names.toSet().size) { "Duplicate Android action" }
        check(android["delivery"] == if (actions.isEmpty()) "none" else "jsonl")
        check(platforms["ohos"] == mapOf(
            "actions" to emptyList<String>(),
            "commands" to emptyMap<String, String>(),
            "delivery" to "none",
            "presentation" to "receiver",
            "nestedPath" to false,
        )) { "OHOS remains unavailable until the actual Core receiver is integrated" }
        return document
    }

    fun nativeFiles(root: File): List<File> {
        check(Files.isDirectory(root.toPath(), LinkOption.NOFOLLOW_LINKS)) {
            "Missing staged JNI input directory: $root"
        }
        val directories = root.listFiles()?.toList()
            ?: throw GradleException("Cannot inspect staged JNI inputs")
        check(directories.map { it.name }.toSet() == abis.toSet()) {
            "Staged JNI input must contain exactly arm64-v8a and x86_64"
        }
        return abis.flatMap { abi ->
            val directory = root.resolve(abi)
            check(Files.isDirectory(directory.toPath(), LinkOption.NOFOLLOW_LINKS)) {
                "ABI input must be a real directory: $abi"
            }
            val files = directory.listFiles()?.toList()
                ?: throw GradleException("Cannot inspect staged ABI: $abi")
            check(files.map { it.name }.toSet() == nativeKinds.keys) {
                "Each ABI requires exactly libqfli_lua.so and libqfli_toolchain.so"
            }
            files.forEach { file ->
                check(Files.isRegularFile(file.toPath(), LinkOption.NOFOLLOW_LINKS)) {
                    "Native input must be a regular file: ${file.name}"
                }
                check(file.length() in 1..2147483648L) { "Invalid native input size" }
            }
            files.sortedBy { it.name }
        }
    }
}

@DisableCachingByDefault(because = "Inventory binds the exact same-attempt staged native bytes")
abstract class GenerateToolchainAssets : DefaultTask() {
    @get:InputDirectory
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val nativeDirectory: DirectoryProperty

    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val capabilitiesFile: RegularFileProperty

    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val productLicense: RegularFileProperty

    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val luaLicense: RegularFileProperty

    @get:Input
    abstract val releaseVersion: Property<String>

    @get:OutputDirectory
    abstract val outputDirectory: DirectoryProperty

    @TaskAction
    fun generate() {
        val capabilityInput = capabilitiesFile.get().asFile
        val capabilities = ToolchainSource.capabilities(capabilityInput)
        val platforms = ToolchainSource.objectValue(capabilities["platforms"], "Platforms")
        val android = ToolchainSource.objectValue(platforms["android"], "Android profile")
        val actions = (android["actions"] as List<*>).map {
            ToolchainSource.objectValue(it, "Action")["action"]
        }
        val nativeRoot = nativeDirectory.get().asFile
        val nativeFiles = ToolchainSource.nativeFiles(nativeRoot).map { file ->
            mapOf(
                "file" to file.name,
                "abi" to file.parentFile.name,
                "kind" to ToolchainSource.nativeKinds.getValue(file.name),
                "size" to file.length(),
                "sha256" to ToolchainSource.sha256(file.inputStream()),
            )
        }
        val outputRoot = outputDirectory.get().asFile
        val expectedPaths = setOf(
            "qfli-toolchain/capabilities.json",
            "qfli-toolchain/manifest.json",
            "qfli-toolchain/data/licenses/GPL-3.0.txt",
            "qfli-toolchain/data/licenses/LUA.txt",
        )
        if (outputRoot.exists()) {
            check(outputRoot.walkTopDown().filter { it.isFile }.all {
                it.relativeTo(outputRoot).invariantSeparatorsPath in expectedPaths
            }) { "Unexpected generated asset; use a fresh hosted workspace" }
        }
        val assetRoot = outputRoot.resolve("qfli-toolchain")
        check(assetRoot.isDirectory || assetRoot.mkdirs()) { "Cannot create toolchain assets directory" }
        val dataFiles = listOf(
            "licenses/GPL-3.0.txt" to productLicense.get().asFile,
            "licenses/LUA.txt" to luaLicense.get().asFile,
        ).map { (path, source) ->
            val target = assetRoot.resolve("data/$path")
            target.parentFile.mkdirs()
            source.copyTo(target, overwrite = true)
            mapOf(
                "path" to path,
                "size" to source.length(),
                "sha256" to ToolchainSource.sha256(source.inputStream()),
                "abi" to "common",
                "source" to mapOf("assetPath" to "qfli-toolchain/data/$path"),
            )
        }
        val manifest = mapOf(
            "schema" to 1,
            "platform" to "android",
            "packageName" to ToolchainSource.packageName,
            "languages" to requireNotNull(capabilities["languages"]),
            "toolchainVersion" to releaseVersion.get(),
            "capabilities" to capabilities,
            "actions" to actions,
            "commands" to emptyMap<String, String>(),
            "driver" to mapOf("file" to "libqfli_toolchain.so", "kind" to "pie"),
            "nativeFiles" to nativeFiles,
            "assets" to mapOf(
                "version" to releaseVersion.get(),
                "archives" to emptyList<String>(),
                "files" to dataFiles,
                "links" to emptyList<String>(),
            ),
            "limits" to mapOf(
                "assetBytes" to dataFiles.sumOf { it.getValue("size") as Long },
                "assetFiles" to dataFiles.size,
                "stdinBytes" to 1048576,
                "argvCount" to 64,
                "argvBytes" to 16384,
                "timeoutMs" to 120000,
                "eventLineBytes" to 65536,
                "retainedOutputBytes" to 131072,
                "artifactBytes" to 33554432,
                "artifactFiles" to 64,
            ),
        )
        capabilityInput.copyTo(assetRoot.resolve("capabilities.json"), overwrite = true)
        assetRoot.resolve("manifest.json").writeText(ToolchainSource.json(manifest), StandardCharsets.UTF_8)
    }
}

@DisableCachingByDefault(because = "Export verifies final APK members against the staged runtime bytes")
abstract class ExportToolchainRelease : DefaultTask() {
    @get:InputDirectory
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val apkDirectory: DirectoryProperty

    @get:InputFile
    @get:PathSensitive(PathSensitivity.NONE)
    abstract val mergedManifest: RegularFileProperty

    @get:InputDirectory
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val nativeDirectory: DirectoryProperty

    @get:InputDirectory
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val generatedAssets: DirectoryProperty

    @get:Input
    abstract val releaseVersion: Property<String>

    @get:OutputDirectory
    abstract val outputDirectory: DirectoryProperty

    @TaskAction
    fun export() {
        val output = outputDirectory.get().asFile
        check(!output.exists() || (output.isDirectory && output.listFiles()?.isEmpty() == true)) {
            "Refusing to replace an existing export; use a fresh hosted workspace"
        }
        val apks = apkDirectory.get().asFile.walkTopDown()
            .filter { it.isFile && it.extension == "apk" }.toList()
        check(apks.size == 1) { "The isolated release must produce exactly one universal APK" }
        val apk = apks.single()
        val nativeRoot = nativeDirectory.get().asFile
        val nativeFiles = ToolchainSource.nativeFiles(nativeRoot)
        val assetRoot = generatedAssets.get().asFile
        val assets = assetRoot.walkTopDown().filter { it.isFile }.toList()
        ZipFile(apk).use { zip ->
            val entries = Collections.list(zip.entries())
            check(entries.map { it.name }.toSet().size == entries.size) { "Duplicate APK ZIP member" }
            check(entries.none { it.name.matches(Regex("classes[0-9]*\\.dex")) }) {
                "This extension must not contain application Dex code"
            }
            val expectedNative = nativeFiles.associateBy { "lib/${it.parentFile.name}/${it.name}" }
            check(entries.filter { !it.isDirectory && it.name.startsWith("lib/") }
                .map { it.name }.toSet() == expectedNative.keys) {
                "Final APK native inventory differs from the exact two-ABI staging input"
            }
            val expectedAssets = assets.associateBy {
                "assets/" + it.relativeTo(assetRoot).invariantSeparatorsPath
            }
            check(entries.filter { !it.isDirectory && it.name.startsWith("assets/") }
                .map { it.name }.toSet() == expectedAssets.keys) {
                "Final APK data inventory differs from generated toolchain assets"
            }
            (expectedNative + expectedAssets).forEach { (name, source) ->
                val entry = zip.getEntry(name) ?: throw GradleException("Missing APK member: $name")
                check(entry.size == source.length()) { "APK member size changed: $name" }
                check(ToolchainSource.sha256(zip.getInputStream(entry)) ==
                    ToolchainSource.sha256(source.inputStream())) {
                    "APK member bytes changed, including an unexpected native strip: $name"
                }
            }
        }
        check(output.isDirectory || output.mkdirs()) { "Cannot create toolchain export directory" }
        apk.copyTo(output.resolve("qfli-toolchain-script-${releaseVersion.get()}-android-arm64-x64.apk"))
        mergedManifest.get().asFile.copyTo(output.resolve("AndroidManifest.xml"))
        logger.lifecycle("Exported an unsigned candidate; hosted package and Next-UID acceptance remain required")
    }
}

val repositoryRoot = layout.projectDirectory.dir("../..").asFile
val pubspecFile = repositoryRoot.resolve("pubspec.yaml")
val versionLines = pubspecFile.readLines().filter { it.startsWith("version:") }
check(versionLines.size == 1) { "pubspec.yaml must contain exactly one version field" }
val versionMatch = Regex("version: +([0-9][A-Za-z0-9._-]{0,63})\\+([1-9][0-9]*) *")
    .matchEntire(versionLines.single())
    ?: throw GradleException("pubspec version must be an exact release-name+build-number")
val toolchainVersion = versionMatch.groupValues[1]
val toolchainVersionCode = versionMatch.groupValues[2].toLongOrNull()
    ?: throw GradleException("pubspec build number is not an integer")
check(toolchainVersionCode in 1..2100000000L) { "pubspec build number exceeds the Android versionCode range" }
val capabilityInput = repositoryRoot.resolve("toolchain/capabilities.json")
val capabilityDocument = ToolchainSource.capabilities(capabilityInput)
val androidProfile = ToolchainSource.objectValue(
    ToolchainSource.objectValue(capabilityDocument["platforms"], "Platforms")["android"],
    "Android profile",
)
val androidActions = (androidProfile["actions"] as List<*>).map {
    ToolchainSource.objectValue(it, "Action")["action"]
}
val stagedJniLibs = repositoryRoot.resolve("build/toolchain-inputs/jniLibs")

android {
    namespace = ToolchainSource.packageName
    compileSdk = 36
    ndkVersion = "27.0.12077973"

    defaultConfig {
        applicationId = ToolchainSource.packageName
        minSdk = 24
        targetSdk = 36
        versionCode = toolchainVersionCode.toInt()
        versionName = toolchainVersion
        ndk.abiFilters.addAll(ToolchainSource.abis)
        manifestPlaceholders.putAll(mapOf(
            "toolchainVersion" to toolchainVersion,
            "toolchainActions" to ToolchainSource.json(androidActions),
            "toolchainCommands" to "{}",
            "toolchainAssetsVersion" to toolchainVersion,
        ))
    }
    sourceSets.getByName("main").jniLibs.setSrcDirs(listOf(stagedJniLibs))
    splits.abi.isEnable = false
    buildFeatures.buildConfig = false
    buildTypes {
        getByName("release") {
            isMinifyEnabled = false
            isShrinkResources = false
            signingConfig = null
        }
    }
    packaging.jniLibs {
        useLegacyPackaging = true
        // Inputs are already final product/runtime and driver bytes. Never strip again.
        keepDebugSymbols.add("**/*.so")
    }
}

androidComponents {
    onVariants(selector().withBuildType("release")) { variant ->
        val generateAssets = tasks.register<GenerateToolchainAssets>("generateToolchainReleaseAssets") {
            nativeDirectory.set(stagedJniLibs)
            capabilitiesFile.set(capabilityInput)
            productLicense.set(repositoryRoot.resolve("LICENSE"))
            luaLicense.set(layout.projectDirectory.file("src/main/licenses/LUA.txt"))
            releaseVersion.set(toolchainVersion)
            outputDirectory.set(layout.buildDirectory.dir("generated/qfli-toolchain/assets"))
        }
        requireNotNull(variant.sources.assets).addGeneratedSourceDirectory(
            generateAssets,
            GenerateToolchainAssets::outputDirectory,
        )
        tasks.register<ExportToolchainRelease>("exportToolchainRelease") {
            group = "distribution"
            description = "Export the unsigned universal candidate after checking exact native/data bytes"
            outputs.upToDateWhen { false }
            apkDirectory.set(variant.artifacts.get(SingleArtifact.APK))
            mergedManifest.set(variant.artifacts.get(SingleArtifact.MERGED_MANIFEST))
            nativeDirectory.set(stagedJniLibs)
            generatedAssets.set(generateAssets.flatMap { it.outputDirectory })
            releaseVersion.set(toolchainVersion)
            outputDirectory.set(layout.buildDirectory.dir("outputs/qfli-toolchain"))
        }
    }
}
