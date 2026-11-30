import os
import uuid
from pathlib import Path

def generate_id():
    return uuid.uuid4().hex[:24].upper()

project_dir = Path("/Users/techiewithbeard/Downloads/vishnu-portfolio/resume_generator/resume-generator/ios/ResumeArchitect")
xcodeproj_dir = project_dir / "ResumeArchitect.xcodeproj"
xcodeproj_dir.mkdir(parents=True, exist_ok=True)

swift_files = []
resource_files = []

for p in (project_dir / "App").rglob("*.swift"):
    swift_files.append(p.relative_to(project_dir))
for p in (project_dir / "Sources/ResumeArchitectCore").rglob("*.swift"):
    swift_files.append(p.relative_to(project_dir))
for p in (project_dir / "Sources/ResumeArchitectCore/Resources").rglob("*.json"):
    resource_files.append(p.relative_to(project_dir))

info_plist_path = Path("App/Info.plist")

# IDs
proj_id = generate_id()
main_group_id = generate_id()
products_group_id = generate_id()
sources_group_id = generate_id()
resources_group_id = generate_id()
frameworks_group_id = generate_id()
target_id = generate_id()
product_ref_id = generate_id()
sources_build_phase_id = generate_id()
resources_build_phase_id = generate_id()
frameworks_build_phase_id = generate_id()
embed_frameworks_id = generate_id()
config_list_target_id = generate_id()
config_list_proj_id = generate_id()
debug_target_config_id = generate_id()
release_target_config_id = generate_id()
debug_proj_config_id = generate_id()
release_proj_config_id = generate_id()

llama_fileref_id = generate_id()
llama_frameworks_bfid = generate_id()
llama_embed_bfid = generate_id()
base_config_fileref_id = generate_id()

file_entries = {}
build_file_entries = {}

for sf in swift_files:
    fid = generate_id()
    bfid = generate_id()
    file_entries[sf] = fid
    build_file_entries[sf] = bfid

for rf in resource_files:
    fid = generate_id()
    bfid = generate_id()
    file_entries[rf] = fid
    build_file_entries[rf] = bfid

plist_fid = generate_id()
file_entries[info_plist_path] = plist_fid

# Build PBXBuildFile section
pbx_build_files = [
    f"\t\t{llama_frameworks_bfid} /* llama.xcframework in Frameworks */ = {{isa = PBXBuildFile; fileRef = {llama_fileref_id} /* llama.xcframework */; }};",
    f"\t\t{llama_embed_bfid} /* llama.xcframework in Embed Frameworks */ = {{isa = PBXBuildFile; fileRef = {llama_fileref_id} /* llama.xcframework */; settings = {{ATTRIBUTES = (CodeSignOnCopy, RemoveHeadersOnCopy, ); }}; }};"
]
for sf in swift_files:
    bfid = build_file_entries[sf]
    fid = file_entries[sf]
    pbx_build_files.append(f"\t\t{bfid} /* {sf.name} in Sources */ = {{isa = PBXBuildFile; fileRef = {fid} /* {sf.name} */; }};")
for rf in resource_files:
    bfid = build_file_entries[rf]
    fid = file_entries[rf]
    pbx_build_files.append(f"\t\t{bfid} /* {rf.name} in Resources */ = {{isa = PBXBuildFile; fileRef = {fid} /* {rf.name} */; }};")

# Build PBXFileReference section
pbx_file_refs = [
    f"\t\t{product_ref_id} /* ResumeArchitect.app */ = {{isa = PBXFileReference; explicitFileType = wrapper.application; includeInIndex = 0; path = ResumeArchitect.app; sourceTree = BUILT_PRODUCTS_DIR; }};",
    f"\t\t{plist_fid} /* Info.plist */ = {{isa = PBXFileReference; lastKnownFileType = text.plist.xml; path = \"App/Info.plist\"; sourceTree = \"<group>\"; }};",
    f"\t\t{llama_fileref_id} /* llama.xcframework */ = {{isa = PBXFileReference; lastKnownFileType = wrapper.xcframework; path = \"Frameworks/llama.xcframework\"; sourceTree = \"<group>\"; }};",
    f"\t\t{base_config_fileref_id} /* Config.xcconfig */ = {{isa = PBXFileReference; lastKnownFileType = text.xcconfig; path = \"Config.xcconfig\"; sourceTree = \"<group>\"; }};"
]
for fpath, fid in file_entries.items():
    if fpath == info_plist_path:
        continue
    ftype = "sourcecode.swift" if fpath.suffix == ".swift" else "text.json"
    pbx_file_refs.append(f"\t\t{fid} /* {fpath.name} */ = {{isa = PBXFileReference; lastKnownFileType = {ftype}; path = \"{fpath}\"; sourceTree = \"<group>\"; }};")

sources_group_lines = [f"\t\t\t\t{file_entries[sf]} /* {sf.name} */," for sf in swift_files]
resources_group_lines = [f"\t\t\t\t{file_entries[rf]} /* {rf.name} */," for rf in resource_files]

sources_phase_files = [f"\t\t\t\t{build_file_entries[sf]} /* {sf.name} in Sources */," for sf in swift_files]
resources_phase_files = [f"\t\t\t\t{build_file_entries[rf]} /* {rf.name} in Resources */," for rf in resource_files]

build_files_str = "\n".join(pbx_build_files)
file_refs_str = "\n".join(pbx_file_refs)
sources_group_str = "\n".join(sources_group_lines)
resources_group_str = "\n".join(resources_group_lines)
sources_phase_str = "\n".join(sources_phase_files)
resources_phase_str = "\n".join(resources_phase_files)

pbxproj_content = f"""// !$*UTF8*$!
{{
	archiveVersion = 1;
	classes = {{
	}};
	objectVersion = 56;
	objects = {{

/* Begin PBXBuildFile section */
{build_files_str}
/* End PBXBuildFile section */

/* Begin PBXCopyFilesBuildPhase section */
		{embed_frameworks_id} /* Embed Frameworks */ = {{
			isa = PBXCopyFilesBuildPhase;
			buildActionMask = 2147483647;
			dstPath = "";
			dstSubfolderSpec = 10;
			files = (
				{llama_embed_bfid} /* llama.xcframework in Embed Frameworks */,
			);
			name = "Embed Frameworks";
			runOnlyForDeploymentPostprocessing = 0;
		}};
/* End PBXCopyFilesBuildPhase section */

/* Begin PBXFileReference section */
{file_refs_str}
/* End PBXFileReference section */

/* Begin PBXFrameworksBuildPhase section */
		{frameworks_build_phase_id} /* Frameworks */ = {{
			isa = PBXFrameworksBuildPhase;
			buildActionMask = 2147483647;
			files = (
				{llama_frameworks_bfid} /* llama.xcframework in Frameworks */,
			);
			runOnlyForDeploymentPostprocessing = 0;
		}};
/* End PBXFrameworksBuildPhase section */

/* Begin PBXGroup section */
		{main_group_id} = {{
			isa = PBXGroup;
			children = (
				{sources_group_id} /* Sources */,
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
			);
			name = Products;
			sourceTree = "<group>";
		}};
		{sources_group_id} /* Sources */ = {{
			isa = PBXGroup;
			children = (
{sources_group_str}
			);
			name = Sources;
			sourceTree = "<group>";
		}};
		{resources_group_id} /* Resources */ = {{
			isa = PBXGroup;
			children = (
{resources_group_str}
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
				{embed_frameworks_id} /* Embed Frameworks */,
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
			);
		}};
/* End PBXProject section */

/* Begin PBXResourcesBuildPhase section */
		{resources_build_phase_id} /* Resources */ = {{
			isa = PBXResourcesBuildPhase;
			buildActionMask = 2147483647;
			files = (
{resources_phase_str}
			);
			runOnlyForDeploymentPostprocessing = 0;
		}};
/* End PBXResourcesBuildPhase section */

/* Begin PBXSourcesBuildPhase section */
		{sources_build_phase_id} /* Sources */ = {{
			isa = PBXSourcesBuildPhase;
			buildActionMask = 2147483647;
			files = (
{sources_phase_str}
			);
			runOnlyForDeploymentPostprocessing = 0;
		}};
/* End PBXSourcesBuildPhase section */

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
				FRAMEWORK_SEARCH_PATHS = (
					"$(inherited)",
					"$(PROJECT_DIR)/Frameworks",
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
				FRAMEWORK_SEARCH_PATHS = (
					"$(inherited)",
					"$(PROJECT_DIR)/Frameworks",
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
/* End XCConfigurationList section */

	}};
	rootObject = {proj_id} /* Project object */;
}}
"""

with open(xcodeproj_dir / "project.pbxproj", "w", encoding="utf-8") as f:
    f.write(pbxproj_content)

print(f"Generated {xcodeproj_dir / 'project.pbxproj'} with {len(swift_files)} Swift files and {len(resource_files)} resources.")
