import os
import uuid
from pathlib import Path

def generate_id():
    return uuid.uuid4().hex[:24].upper()

project_dir = Path("/Users/techiewithbeard/Downloads/vishnu-portfolio/resume_generator/resume-generator/ios/ResumeArchitect")
xcodeproj_dir = project_dir / "ResumeArchitect.xcodeproj"
xcodeproj_dir.mkdir(parents=True, exist_ok=True)
schemes_dir = xcodeproj_dir / "xcshareddata" / "xcschemes"
schemes_dir.mkdir(parents=True, exist_ok=True)

swift_files = []
resource_files = []
ui_test_files = []

for p in sorted((project_dir / "App").rglob("*.swift")):
    swift_files.append(p.relative_to(project_dir))
for p in sorted((project_dir / "Sources/ResumeArchitectCore").rglob("*.swift")):
    swift_files.append(p.relative_to(project_dir))
for p in sorted((project_dir / "Sources/ResumeArchitectCore/Resources").rglob("*.json")):
    resource_files.append(p.relative_to(project_dir))
if (project_dir / "Tests/ResumeArchitectUITests").exists():
    for p in sorted((project_dir / "Tests/ResumeArchitectUITests").rglob("*.swift")):
        ui_test_files.append(p.relative_to(project_dir))

info_plist_path = Path("App/Info.plist")

# Main target IDs
proj_id = generate_id()
main_group_id = generate_id()
products_group_id = generate_id()
sources_group_id = generate_id()
resources_group_id = generate_id()
frameworks_group_id = generate_id()
ui_tests_group_id = generate_id()
target_id = generate_id()
product_ref_id = generate_id()
sources_build_phase_id = generate_id()
resources_build_phase_id = generate_id()
frameworks_build_phase_id = generate_id()
embed_script_phase_id = generate_id()
config_list_target_id = generate_id()
config_list_proj_id = generate_id()
debug_target_config_id = generate_id()
release_target_config_id = generate_id()
debug_proj_config_id = generate_id()
release_proj_config_id = generate_id()

# UI Test target IDs
ui_target_id = generate_id()
ui_product_ref_id = generate_id()
ui_sources_phase_id = generate_id()
ui_frameworks_phase_id = generate_id()
ui_resources_phase_id = generate_id()
ui_config_list_id = generate_id()
ui_debug_config_id = generate_id()
ui_release_config_id = generate_id()
ui_target_dep_id = generate_id()
ui_container_proxy_id = generate_id()

llama_fileref_id = generate_id()
base_config_fileref_id = generate_id()

file_entries = {}
build_file_entries = {}

for sf in swift_files + ui_test_files:
    file_entries[sf] = generate_id()
    build_file_entries[sf] = generate_id()

for rf in resource_files:
    file_entries[rf] = generate_id()
    build_file_entries[rf] = generate_id()

plist_fid = generate_id()
file_entries[info_plist_path] = plist_fid

pbx_build_files = []
for sf in swift_files + ui_test_files:
    pbx_build_files.append(
        f"\t\t{build_file_entries[sf]} /* {sf.name} in Sources */ = {{isa = PBXBuildFile; fileRef = {file_entries[sf]} /* {sf.name} */; }};"
    )
for rf in resource_files:
    pbx_build_files.append(
        f"\t\t{build_file_entries[rf]} /* {rf.name} in Resources */ = {{isa = PBXBuildFile; fileRef = {file_entries[rf]} /* {rf.name} */; }};"
    )

pbx_file_refs = [
    f"\t\t{product_ref_id} /* ResumeArchitect.app */ = {{isa = PBXFileReference; explicitFileType = wrapper.application; includeInIndex = 0; path = ResumeArchitect.app; sourceTree = BUILT_PRODUCTS_DIR; }};",
    f"\t\t{ui_product_ref_id} /* ResumeArchitectUITests.xctest */ = {{isa = PBXFileReference; explicitFileType = wrapper.cfbundle; includeInIndex = 0; path = ResumeArchitectUITests.xctest; sourceTree = BUILT_PRODUCTS_DIR; }};",
    f"\t\t{plist_fid} /* Info.plist */ = {{isa = PBXFileReference; lastKnownFileType = text.plist.xml; path = \"App/Info.plist\"; sourceTree = \"<group>\"; }};",
    f"\t\t{llama_fileref_id} /* llama.xcframework */ = {{isa = PBXFileReference; lastKnownFileType = wrapper.xcframework; path = \"Frameworks/llama.xcframework\"; sourceTree = \"<group>\"; }};",
    f"\t\t{base_config_fileref_id} /* Config.xcconfig */ = {{isa = PBXFileReference; lastKnownFileType = text.xcconfig; path = \"Config.xcconfig\"; sourceTree = \"<group>\"; }};"
]
for fpath, fid in file_entries.items():
    if fpath == info_plist_path:
        continue
    ftype = "sourcecode.swift" if fpath.suffix == ".swift" else "text.json"
    pbx_file_refs.append(
        f"\t\t{fid} /* {fpath.name} */ = {{isa = PBXFileReference; lastKnownFileType = {ftype}; path = \"{fpath}\"; sourceTree = \"<group>\"; }};"
    )

sources_group_lines = [f"\t\t\t\t{file_entries[sf]} /* {sf.name} */," for sf in swift_files]
ui_tests_group_lines = [f"\t\t\t\t{file_entries[sf]} /* {sf.name} */," for sf in ui_test_files]
resources_group_lines = [f"\t\t\t\t{file_entries[rf]} /* {rf.name} */," for rf in resource_files]

sources_phase_files = [f"\t\t\t\t{build_file_entries[sf]} /* {sf.name} in Sources */," for sf in swift_files]
ui_sources_phase_files = [f"\t\t\t\t{build_file_entries[sf]} /* {sf.name} in Sources */," for sf in ui_test_files]
resources_phase_files = [f"\t\t\t\t{build_file_entries[rf]} /* {rf.name} in Resources */," for rf in resource_files]

pbxproj_content = f"""// !$*UTF8*$!
{{
	archiveVersion = 1;
	classes = {{
	}};
	objectVersion = 56;
	objects = {{

/* Begin PBXBuildFile section */
{chr(10).join(pbx_build_files)}
/* End PBXBuildFile section */

/* Begin PBXContainerItemProxy section */
		{ui_container_proxy_id} /* PBXContainerItemProxy */ = {{
			isa = PBXContainerItemProxy;
			containerPortal = {proj_id} /* Project object */;
			proxyType = 1;
			remoteGlobalIDString = {target_id};
			remoteInfo = ResumeArchitect;
		}};
/* End PBXContainerItemProxy section */

/* Begin PBXShellScriptBuildPhase section */
		{embed_script_phase_id} /* Embed llama.framework (Device Only) */ = {{
			isa = PBXShellScriptBuildPhase;
			buildActionMask = 2147483647;
			files = (
			);
			inputPaths = (
			);
			name = "Embed llama.framework (Device Only)";
			outputPaths = (
			);
			runOnlyForDeploymentPostprocessing = 0;
			shellPath = /bin/sh;
			shellScript = "if [ \\"$PLATFORM_NAME\\" = \\"iphoneos\\" ]; then\\n  SRC=\\"${{PROJECT_DIR}}/Frameworks/llama.xcframework/ios-arm64/llama.framework\\"\\n  DST=\\"${{TARGET_BUILD_DIR}}/${{FRAMEWORKS_FOLDER_PATH}}\\"\\n  mkdir -p \\"$DST\\"\\n  rm -rf \\"$DST/llama.framework\\"\\n  cp -R \\"$SRC\\" \\"$DST/\\"\\n  if [ -n \\"$EXPANDED_CODE_SIGN_IDENTITY\\" ]; then\\n    /usr/bin/codesign --force --sign \\"$EXPANDED_CODE_SIGN_IDENTITY\\" --preserve-metadata=identifier,entitlements \\"$DST/llama.framework\\"\\n  fi\\nfi\\n";
		}};
/* End PBXShellScriptBuildPhase section */

/* Begin PBXFileReference section */
{chr(10).join(pbx_file_refs)}
/* End PBXFileReference section */

/* Begin PBXFrameworksBuildPhase section */
		{frameworks_build_phase_id} /* Frameworks */ = {{
			isa = PBXFrameworksBuildPhase;
			buildActionMask = 2147483647;
			files = (
			);
			runOnlyForDeploymentPostprocessing = 0;
		}};
		{ui_frameworks_phase_id} /* Frameworks */ = {{
			isa = PBXFrameworksBuildPhase;
			buildActionMask = 2147483647;
			files = (
			);
			runOnlyForDeploymentPostprocessing = 0;
		}};
/* End PBXFrameworksBuildPhase section */

/* Begin PBXGroup section */
		{main_group_id} = {{
			isa = PBXGroup;
			children = (
				{sources_group_id} /* Sources */,
				{ui_tests_group_id} /* UITests */,
				{frameworks_group_id} /* Frameworks */,
				{resources_group_id} /* Resources */,
				{base_config_fileref_id} /* Config.xcconfig */,
				{plist_fid} /* Info.plist */,
				{products_group_id} /* Products */,
			);
			sourceTree = "<group>";
		}};
		{frameworks_group_id} /* Frameworks */ = {{
			isa = PBXGroup;
			children = (
				{llama_fileref_id} /* llama.xcframework */,
			);
			name = Frameworks;
			sourceTree = "<group>";
		}};
		{products_group_id} /* Products */ = {{
			isa = PBXGroup;
			children = (
				{product_ref_id} /* ResumeArchitect.app */,
				{ui_product_ref_id} /* ResumeArchitectUITests.xctest */,
			);
			name = Products;
			sourceTree = "<group>";
		}};
		{sources_group_id} /* Sources */ = {{
			isa = PBXGroup;
			children = (
{chr(10).join(sources_group_lines)}
			);
			name = Sources;
			sourceTree = "<group>";
		}};
		{ui_tests_group_id} /* UITests */ = {{
			isa = PBXGroup;
			children = (
{chr(10).join(ui_tests_group_lines)}
			);
			name = UITests;
			sourceTree = "<group>";
		}};
		{resources_group_id} /* Resources */ = {{
			isa = PBXGroup;
			children = (
{chr(10).join(resources_group_lines)}
			);
			name = Resources;
			sourceTree = "<group>";
		}};
/* End PBXGroup section */

/* Begin PBXNativeTarget section */
		{target_id} /* ResumeArchitect */ = {{
			isa = PBXNativeTarget;
			buildConfigurationList = {config_list_target_id} /* Build configuration list for PBXNativeTarget "ResumeArchitect" */;
			buildPhases = (
				{sources_build_phase_id} /* Sources */,
				{frameworks_build_phase_id} /* Frameworks */,
				{resources_build_phase_id} /* Resources */,
				{embed_script_phase_id} /* Embed llama.framework (Device Only) */,
			);
			buildRules = (
			);
			dependencies = (
			);
			name = ResumeArchitect;
			productName = ResumeArchitect;
			productReference = {product_ref_id} /* ResumeArchitect.app */;
			productType = "com.apple.product-type.application";
		}};
		{ui_target_id} /* ResumeArchitectUITests */ = {{
			isa = PBXNativeTarget;
			buildConfigurationList = {ui_config_list_id} /* Build configuration list for PBXNativeTarget "ResumeArchitectUITests" */;
			buildPhases = (
				{ui_sources_phase_id} /* Sources */,
				{ui_frameworks_phase_id} /* Frameworks */,
				{ui_resources_phase_id} /* Resources */,
			);
			buildRules = (
			);
			dependencies = (
				{ui_target_dep_id} /* PBXTargetDependency */,
			);
			name = ResumeArchitectUITests;
			productName = ResumeArchitectUITests;
			productReference = {ui_product_ref_id} /* ResumeArchitectUITests.xctest */;
			productType = "com.apple.product-type.bundle.ui-testing";
		}};
/* End PBXNativeTarget section */

/* Begin PBXProject section */
		{proj_id} /* Project object */ = {{
			isa = PBXProject;
			attributes = {{
				BuildIndependentTargetsInParallel = 1;
				LastUpgradeCheck = 1600;
				TargetAttributes = {{
					{target_id} = {{
						CreatedOnToolsVersion = 16.0;
						DevelopmentTeam = "";
						ProvisioningStyle = Automatic;
					}};
					{ui_target_id} = {{
						CreatedOnToolsVersion = 16.0;
						TestTargetID = {target_id};
						DevelopmentTeam = "";
						ProvisioningStyle = Automatic;
					}};
				}};
			}};
			buildConfigurationList = {config_list_proj_id} /* Build configuration list for PBXProject "ResumeArchitect" */;
			compatibilityVersion = "Xcode 14.0";
			developmentRegion = en;
			hasScannedForEncodings = 0;
			knownRegions = (
				en,
				Base,
			);
			mainGroup = {main_group_id};
			productRefGroup = {products_group_id} /* Products */;
			projectDirPath = "";
			projectRoot = "";
			targets = (
				{target_id} /* ResumeArchitect */,
				{ui_target_id} /* ResumeArchitectUITests */,
			);
		}};
/* End PBXProject section */

/* Begin PBXResourcesBuildPhase section */
		{resources_build_phase_id} /* Resources */ = {{
			isa = PBXResourcesBuildPhase;
			buildActionMask = 2147483647;
			files = (
{chr(10).join(resources_phase_files)}
			);
			runOnlyForDeploymentPostprocessing = 0;
		}};
		{ui_resources_phase_id} /* Resources */ = {{
			isa = PBXResourcesBuildPhase;
			buildActionMask = 2147483647;
			files = (
			);
			runOnlyForDeploymentPostprocessing = 0;
		}};
/* End PBXResourcesBuildPhase section */

/* Begin PBXSourcesBuildPhase section */
		{sources_build_phase_id} /* Sources */ = {{
			isa = PBXSourcesBuildPhase;
			buildActionMask = 2147483647;
			files = (
{chr(10).join(sources_phase_files)}
			);
			runOnlyForDeploymentPostprocessing = 0;
		}};
		{ui_sources_phase_id} /* Sources */ = {{
			isa = PBXSourcesBuildPhase;
			buildActionMask = 2147483647;
			files = (
{chr(10).join(ui_sources_phase_files)}
			);
			runOnlyForDeploymentPostprocessing = 0;
		}};
/* End PBXSourcesBuildPhase section */

/* Begin PBXTargetDependency section */
		{ui_target_dep_id} /* PBXTargetDependency */ = {{
			isa = PBXTargetDependency;
			target = {target_id} /* ResumeArchitect */;
			targetProxy = {ui_container_proxy_id} /* PBXContainerItemProxy */;
		}};
/* End PBXTargetDependency section */

/* Begin XCBuildConfiguration section */
		{debug_proj_config_id} /* Debug */ = {{
			isa = XCBuildConfiguration;
			buildSettings = {{
				ALWAYS_SEARCH_USER_PATHS = NO;
				CLANG_ANALYZER_NONNULL = YES;
				CLANG_CXX_LANGUAGE_STANDARD = "gnu++20";
				CLANG_ENABLE_MODULES = YES;
				CLANG_ENABLE_OBJC_ARC = YES;
				ENABLE_TESTABILITY = YES;
				GCC_DYNAMIC_NO_PIC = NO;
				GCC_OPTIMIZATION_LEVEL = 0;
				GCC_PREPROCESSOR_DEFINITIONS = (
					"DEBUG=1",
					"$(inherited)",
				);
				IPHONEOS_DEPLOYMENT_TARGET = 17.0;
				MTL_ENABLE_DEBUG_INFO = INCLUDE_SOURCE;
				ONLY_ACTIVE_ARCH = YES;
				SDKROOT = iphoneos;
				SWIFT_ACTIVE_COMPILATION_CONDITIONS = "DEBUG $(inherited)";
				SWIFT_OPTIMIZATION_LEVEL = "-Onone";
				SWIFT_VERSION = 5.0;
			}};
			name = Debug;
		}};
		{release_proj_config_id} /* Release */ = {{
			isa = XCBuildConfiguration;
			buildSettings = {{
				ALWAYS_SEARCH_USER_PATHS = NO;
				CLANG_ANALYZER_NONNULL = YES;
				CLANG_CXX_LANGUAGE_STANDARD = "gnu++20";
				CLANG_ENABLE_MODULES = YES;
				CLANG_ENABLE_OBJC_ARC = YES;
				ENABLE_NS_ASSERTIONS = NO;
				IPHONEOS_DEPLOYMENT_TARGET = 17.0;
				MTL_ENABLE_DEBUG_INFO = NO;
				SDKROOT = iphoneos;
				SWIFT_COMPILATION_MODE = wholemodule;
				SWIFT_OPTIMIZATION_LEVEL = "-O";
				SWIFT_VERSION = 5.0;
				VALIDATE_PRODUCT = YES;
			}};
			name = Release;
		}};
		{debug_target_config_id} /* Debug */ = {{
			isa = XCBuildConfiguration;
			baseConfigurationReference = {base_config_fileref_id} /* Config.xcconfig */;
			buildSettings = {{
				ASSETCATALOG_COMPILER_APPICON_NAME = AppIcon;
				CODE_SIGN_STYLE = Automatic;
				CURRENT_PROJECT_VERSION = 1;
				DEVELOPMENT_ASSET_PATHS = "";
				DEVELOPMENT_TEAM = "";
				ENABLE_DEBUG_DYLIB = NO;
				ENABLE_PREVIEWS = NO;
				"FRAMEWORK_SEARCH_PATHS[sdk=iphoneos*]" = (
					"$(inherited)",
					"$(PROJECT_DIR)/Frameworks/llama.xcframework/ios-arm64",
				);
				"OTHER_LDFLAGS[sdk=iphoneos*]" = (
					"$(inherited)",
					"-framework",
					llama,
					"-lc++",
				);
				GENERATE_INFOPLIST_FILE = NO;
				INFOPLIST_FILE = App/Info.plist;
				INFOPLIST_KEY_CFBundleDisplayName = ResumeArchitect;
				LD_RUNPATH_SEARCH_PATHS = (
					"$(inherited)",
					"@executable_path/Frameworks",
				);
				MARKETING_VERSION = 1.0;
				PRODUCT_BUNDLE_IDENTIFIER = com.techiewithbeard.ResumeArchitect;
				PRODUCT_NAME = "$(TARGET_NAME)";
				SWIFT_EMIT_LOC_STRINGS = YES;
				SWIFT_VERSION = 5.0;
				TARGETED_DEVICE_FAMILY = "1,2";
			}};
			name = Debug;
		}};
		{release_target_config_id} /* Release */ = {{
			isa = XCBuildConfiguration;
			baseConfigurationReference = {base_config_fileref_id} /* Config.xcconfig */;
			buildSettings = {{
				ASSETCATALOG_COMPILER_APPICON_NAME = AppIcon;
				CODE_SIGN_STYLE = Automatic;
				CURRENT_PROJECT_VERSION = 1;
				DEVELOPMENT_ASSET_PATHS = "";
				DEVELOPMENT_TEAM = "";
				ENABLE_DEBUG_DYLIB = NO;
				ENABLE_PREVIEWS = NO;
				"FRAMEWORK_SEARCH_PATHS[sdk=iphoneos*]" = (
					"$(inherited)",
					"$(PROJECT_DIR)/Frameworks/llama.xcframework/ios-arm64",
				);
				"OTHER_LDFLAGS[sdk=iphoneos*]" = (
					"$(inherited)",
					"-framework",
					llama,
					"-lc++",
				);
				GENERATE_INFOPLIST_FILE = NO;
				INFOPLIST_FILE = App/Info.plist;
				INFOPLIST_KEY_CFBundleDisplayName = ResumeArchitect;
				LD_RUNPATH_SEARCH_PATHS = (
					"$(inherited)",
					"@executable_path/Frameworks",
				);
				MARKETING_VERSION = 1.0;
				PRODUCT_BUNDLE_IDENTIFIER = com.techiewithbeard.ResumeArchitect;
				PRODUCT_NAME = "$(TARGET_NAME)";
				SWIFT_EMIT_LOC_STRINGS = YES;
				SWIFT_VERSION = 5.0;
				TARGETED_DEVICE_FAMILY = "1,2";
			}};
			name = Release;
		}};
		{ui_debug_config_id} /* Debug */ = {{
			isa = XCBuildConfiguration;
			baseConfigurationReference = {base_config_fileref_id} /* Config.xcconfig */;
			buildSettings = {{
				ALWAYS_EMBED_SWIFT_STANDARD_LIBRARIES = YES;
				CODE_SIGN_STYLE = Automatic;
				CURRENT_PROJECT_VERSION = 1;
				DEVELOPMENT_TEAM = "";
				GENERATE_INFOPLIST_FILE = YES;
				MARKETING_VERSION = 1.0;
				PRODUCT_BUNDLE_IDENTIFIER = com.techiewithbeard.ResumeArchitectUITests;
				PRODUCT_NAME = "$(TARGET_NAME)";
				SWIFT_EMIT_LOC_STRINGS = NO;
				SWIFT_VERSION = 5.0;
				TARGETED_DEVICE_FAMILY = "1,2";
				TEST_TARGET_NAME = ResumeArchitect;
				USES_XCTRUNNER = YES;
			}};
			name = Debug;
		}};
		{ui_release_config_id} /* Release */ = {{
			isa = XCBuildConfiguration;
			baseConfigurationReference = {base_config_fileref_id} /* Config.xcconfig */;
			buildSettings = {{
				ALWAYS_EMBED_SWIFT_STANDARD_LIBRARIES = YES;
				CODE_SIGN_STYLE = Automatic;
				CURRENT_PROJECT_VERSION = 1;
				DEVELOPMENT_TEAM = "";
				GENERATE_INFOPLIST_FILE = YES;
				MARKETING_VERSION = 1.0;
				PRODUCT_BUNDLE_IDENTIFIER = com.techiewithbeard.ResumeArchitectUITests;
				PRODUCT_NAME = "$(TARGET_NAME)";
				SWIFT_EMIT_LOC_STRINGS = NO;
				SWIFT_VERSION = 5.0;
				TARGETED_DEVICE_FAMILY = "1,2";
				TEST_TARGET_NAME = ResumeArchitect;
				USES_XCTRUNNER = YES;
			}};
			name = Release;
		}};
/* End XCBuildConfiguration section */

/* Begin XCConfigurationList section */
		{config_list_proj_id} /* Build configuration list for PBXProject "ResumeArchitect" */ = {{
			isa = XCConfigurationList;
			buildConfigurations = (
				{debug_proj_config_id} /* Debug */,
				{release_proj_config_id} /* Release */,
			);
			defaultConfigurationIsVisible = 0;
			defaultConfigurationName = Release;
		}};
		{config_list_target_id} /* Build configuration list for PBXNativeTarget "ResumeArchitect" */ = {{
			isa = XCConfigurationList;
			buildConfigurations = (
				{debug_target_config_id} /* Debug */,
				{release_target_config_id} /* Release */,
			);
			defaultConfigurationIsVisible = 0;
			defaultConfigurationName = Release;
		}};
		{ui_config_list_id} /* Build configuration list for PBXNativeTarget "ResumeArchitectUITests" */ = {{
			isa = XCConfigurationList;
			buildConfigurations = (
				{ui_debug_config_id} /* Debug */,
				{ui_release_config_id} /* Release */,
			);
			defaultConfigurationIsVisible = 0;
			defaultConfigurationName = Release;
		}};
/* End XCConfigurationList section */

	}};
	rootObject = {proj_id} /* Project object */;
}}
"""

with open(xcodeproj_dir / "project.pbxproj", "w", encoding="utf-8") as f:
    f.write(pbxproj_content)

scheme_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<Scheme
   LastUpgradeVersion = "1600"
   version = "1.7">
   <BuildAction
      parallelizeBuildables = "YES"
      buildImplicitDependencies = "YES">
      <BuildActionEntries>
         <BuildActionEntry
            buildForTesting = "YES"
            buildForRunning = "YES"
            buildForProfiling = "YES"
            buildForArchiving = "YES"
            buildForAnalyzing = "YES">
            <BuildableReference
               BuildableIdentifier = "primary"
               BlueprintIdentifier = "{target_id}"
               BuildableName = "ResumeArchitect.app"
               BlueprintName = "ResumeArchitect"
               ReferencedContainer = "container:ResumeArchitect.xcodeproj">
            </BuildableReference>
         </BuildActionEntry>
      </BuildActionEntries>
   </BuildAction>
   <TestAction
      buildConfiguration = "Debug"
      selectedDebuggerIdentifier = "Xcode.DebuggerFoundation.Debugger.LLDB"
      selectedLauncherIdentifier = "Xcode.DebuggerFoundation.Launcher.LLDB"
      shouldUseLaunchSchemeArgsEnv = "YES">
      <Testables>
         <TestableReference
            skipped = "NO"
            parallelizable = "NO">
            <BuildableReference
               BuildableIdentifier = "primary"
               BlueprintIdentifier = "{ui_target_id}"
               BuildableName = "ResumeArchitectUITests.xctest"
               BlueprintName = "ResumeArchitectUITests"
               ReferencedContainer = "container:ResumeArchitect.xcodeproj">
            </BuildableReference>
         </TestableReference>
      </Testables>
   </TestAction>
   <LaunchAction
      buildConfiguration = "Debug"
      selectedDebuggerIdentifier = "Xcode.DebuggerFoundation.Debugger.LLDB"
      selectedLauncherIdentifier = "Xcode.DebuggerFoundation.Launcher.LLDB"
      launchStyle = "0"
      useCustomWorkingDirectory = "NO"
      ignoresPersistentStateOnLaunch = "NO"
      debugDocumentVersioning = "YES"
      debugServiceExtension = "internal"
      allowLocationSimulation = "YES">
      <BuildableProductRunnable
         runnableDebuggingMode = "0">
         <BuildableReference
            BuildableIdentifier = "primary"
            BlueprintIdentifier = "{target_id}"
            BuildableName = "ResumeArchitect.app"
            BlueprintName = "ResumeArchitect"
            ReferencedContainer = "container:ResumeArchitect.xcodeproj">
         </BuildableReference>
      </BuildableProductRunnable>
   </LaunchAction>
</Scheme>
"""

with open(schemes_dir / "ResumeArchitect.xcscheme", "w", encoding="utf-8") as f:
    f.write(scheme_content)

print(f"Generated {xcodeproj_dir / 'project.pbxproj'} with {len(swift_files)} app Swift files, {len(ui_test_files)} UI test files, and {len(resource_files)} resources.")
