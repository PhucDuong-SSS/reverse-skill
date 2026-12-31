"""Bounded, read-only manifest and ZIP inventory. No extraction, signing or execution."""
import re
from pathlib import Path
import struct
import xml.etree.ElementTree as ET
import zipfile

from collection_common import CollectionError, hash_file, require, safe_package

MAX_MANIFEST = 4*1024*1024
MAX_APK = 2*1024*1024*1024
MAX_ENTRIES = 150000
ANDROID_URI="http://schemas.android.com/apk/res/android"
ANDROID="{"+ANDROID_URI+"}"
NO_INDEX=0xffffffff
SPLIT_NAME=re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,199}\Z")


def unpack(fmt,b,off):
    n=struct.calcsize(fmt)
    require(0<=off and off+n<=len(b),"Truncated binary manifest")
    return struct.unpack_from(fmt,b,off)


def chunk(b,off,limit):
    kind,header,size=unpack("<HHI",b,off)
    require(8<=header<=size and off+size<=limit,"Invalid binary XML chunk")
    return kind,header,size


def length8(b,off,limit):
    require(off<limit,"Invalid UTF-8 string length")
    n=b[off];off+=1
    if n&128:
        require(off<limit,"Truncated UTF-8 string length")
        n=((n&127)<<8)|b[off];off+=1
    return n,off


def length16(b,off,limit):
    require(off+2<=limit,"Invalid UTF-16 string length")
    n=unpack("<H",b,off)[0];off+=2
    if n&0x8000:
        require(off+2<=limit,"Truncated UTF-16 string length")
        n=((n&0x7fff)<<16)|unpack("<H",b,off)[0];off+=2
    return n,off


def strings_from_pool(data,header,size):
    require(header>=28,"Invalid binary XML string pool")
    count,styles,flags,start,styles_start=unpack("<IIIII",data,8)
    require(count<=150000 and styles<=150000 and header+4*(count+styles)<=start<=size,
            "Invalid binary XML string offsets")
    end=styles_start or size
    require(start<=end<=size,"Invalid string data bounds")
    cache={}
    def at(index):
        if index==NO_INDEX:return None
        require(index<count,"Binary XML string index out of bounds")
        if index in cache:return cache[index]
        off=start+unpack("<I",data,header+4*index)[0]
        require(start<=off<end,"Binary XML string offset out of bounds")
        if flags&0x100:
            _,off=length8(data,off,end)
            n,off=length8(data,off,end)
            require(n<=MAX_MANIFEST and off+n<end and data[off+n]==0,"Invalid UTF-8 pool string")
            value=data[off:off+n].decode("utf-8")
        else:
            n,off=length16(data,off,end)
            require(n<=MAX_MANIFEST//2 and off+2*n+2<=end and data[off+2*n:off+2*n+2]==b"\0\0","Invalid UTF-16 pool string")
            value=data[off:off+2*n].decode("utf-16-le")
        cache[index]=value
        return value
    return at


def attr_value(data,off,strings):
    ns,name,raw=unpack("<III",data,off)
    value_size,res0,type_id,value=unpack("<HBBI",data,off+12)
    require(value_size==8 and res0==0,"Unsupported binary XML value")
    ns= strings(ns); name=strings(name)
    require(bool(name),"Empty XML attribute name")
    key="{"+ns+"}"+name if ns else name
    if type_id==0x03:
        val=strings(value)
    elif type_id in (0x10,0x11):
        val=str(value)
    elif type_id==0x12:
        val="true" if value else "false"
    elif type_id in (0x01,0x02,0x07,0x08):
        val=None  # unresolved resource reference; do not treat references as literals
    elif raw!=NO_INDEX:
        val=strings(raw)
    else:
        val=None
    return key,val


def binary_tree(raw):
    kind,header,size=chunk(raw,0,len(raw))
    require(kind==3 and size==len(raw),"Not a supported Android binary XML document")
    off=header;strings=None;stack=[];root=None;nodes=0
    while off<size:
        tag,h,n=chunk(raw,off,size)
        data=raw[off:off+n]
        if tag==1:
            require(strings is None,"Duplicate binary XML string pool")
            strings=strings_from_pool(data,h,n)
        elif tag==0x0102:
            require(strings is not None and h>=16 and h+20<=n,"Invalid start element")
            ns,name,attr_start,attr_size,attr_count,_,_,_=unpack("<IIHHHHHH",data,h)
            require(attr_start>=20 and attr_size>=20 and h+attr_start+attr_size*attr_count<=n and attr_count<=4096,
                    "Invalid binary XML attribute array")
            ns=strings(ns);name=strings(name)
            require(name,"Empty XML tag")
            kval="{"+ns+"}"+name if ns else name
            attrs={}
            for i in range(attr_count):
                k,v=attr_value(data,h+attr_start+i*attr_size,strings)
                require(k not in attrs,"Duplicate XML attribute")
                if v is not None:attrs[k]=v
            element=ET.Element(kval,attrs)
            nodes+=1
            require(nodes<=50000 and len(stack)<128,"Manifest tree too large")
            if stack:stack[-1].append(element)
            else:
                require(root is None,"Multiple manifest roots")
                root=element
            stack.append(element)
        elif tag==0x0103:
            require(strings is not None and h>=16 and h+8<=n and stack,"Invalid end element")
            ns,name=unpack("<II",data,h)
            ns=strings(ns);name=strings(name)
            require(name,"Empty XML end tag")
            expect="{"+ns+"}"+name if ns else name
            require(stack.pop().tag==expect,"Unbalanced XML tags")
        # Other namespace/resource-map/cdata chunks are not used by inventory.
        off+=n
    require(root is not None and not stack,"Incomplete binary XML manifest")
    return root


def decode_manifest(raw):
    require(0<len(raw)<=MAX_MANIFEST,"Manifest size outside allowed limit")
    # Binary XML always begins with RES_XML_TYPE=3. Plain XML supported for fixtures/dev.
    if raw[:2]==b"\x03\x00":
        return binary_tree(raw),"binary_axml"
    check=raw.replace(b"\0",b"").upper()
    require(b"<!DOCTYPE" not in check and b"<!ENTITY" not in check,"DTD/entity declarations refused")
    try:
        return ET.fromstring(raw),"text_xml"
    except ET.ParseError as exc:
        raise CollectionError("Manifest format not supported") from exc


def uint32(text,field):
    require(text is not None, "Manifest missing "+field)
    try:
        n=int(text,16) if text.lower().startswith("0x") else int(text,10)
    except (ValueError,AttributeError) as exc:
        raise CollectionError("Invalid manifest "+field) from exc
    require(0<=n<=0xffffffff,"Manifest "+field+" out of range")
    return n


def manifest_fields(raw):
    root,format_=decode_manifest(raw)
    require(root.tag=="manifest","Not an Android manifest")
    package=root.get("package")
    require(bool(package),"Manifest missing package name")
    safe_package(package)
    code=uint32(root.get(ANDROID+"versionCode"),"versionCode")
    major=uint32(root.get(ANDROID+"versionCodeMajor","0"),"versionCodeMajor")
    split=root.get("split") or None
    config=root.get("configForSplit")
    if config is None:config=root.get(ANDROID+"configForSplit")
    for name in (split, config or None):
        require(name is None or SPLIT_NAME.fullmatch(name),"Invalid split name")
    features=root.get(ANDROID+"isFeatureSplit")
    dependencies=[]
    for el in root.findall("uses-split"):
        name=el.get(ANDROID+"name")
        require(name and SPLIT_NAME.fullmatch(name),"Invalid uses-split name")
        dependencies.append(name)
    kind="base" if split is None else ("configuration" if config is not None or split.startswith("config.") or ".config." in split else "feature_or_other")
    permissions=set()
    for el in root:
        if el.tag in ("uses-permission","uses-permission-sdk-23","uses-permission-sdk-m"):
            v=el.get(ANDROID+"name")
            if v:permissions.add(v)
    sdk=root.find("uses-sdk")
    return {
      "packageName":package,"versionCode":str((major<<32)|code),"versionName":root.get(ANDROID+"versionName"),
      "splitName":split,"configForSplit":config,"kind":kind,"isFeatureSplit":features=="true" if features is not None else None,
      "usesSplits":sorted(set(dependencies)),"manifestFormat":format_,"permissions":sorted(permissions),
      "minSdk":sdk.get(ANDROID+"minSdkVersion") if sdk is not None else None,
      "targetSdk":sdk.get(ANDROID+"targetSdkVersion") if sdk is not None else None,
      "componentCounts":{k:len(root.findall("application/"+k)) for k in ("activity","activity-alias","service","receiver","provider")}
    }


def inspect_apk(path):
    path=Path(path)
    require(path.is_file() and not path.is_symlink() and path.suffix.lower()==".apk","Expected regular .apk file")
    size=path.stat().st_size
    require(0<size<=MAX_APK,"APK file size outside 2 GiB cap")
    try:
        with zipfile.ZipFile(path) as apk:
            infos=apk.infolist()
            require(0<len(infos)<=MAX_ENTRIES,"APK entry count outside allowed limit")
            mi=[item for item in infos if item.filename=="AndroidManifest.xml"]
            require(len(mi)==1 and 0<mi[0].file_size<=MAX_MANIFEST,"Exactly one bounded AndroidManifest.xml required")
            with apk.open(mi[0]) as f:raw=f.read(MAX_MANIFEST+1)
            data=manifest_fields(raw)
            names={i.filename for i in infos if not i.is_dir()}
    except (zipfile.BadZipFile,RuntimeError,UnicodeDecodeError,struct.error,ET.ParseError) as exc:
        raise CollectionError("Invalid/unsupported APK manifest: "+path.name) from exc
    data.update(file=path.name,sha256=hash_file(path),sizeBytes=size,fileCount=len(names),
                dexCount=sum(bool(re.fullmatch(r"classes(?:[0-9]+)?\.dex",n)) for n in names),
                nativeLibraryCount=sum(n.startswith("lib/") and n.endswith(".so") for n in names),
                abis=sorted({n.split("/")[1] for n in names if n.startswith("lib/") and n.endswith(".so") and len(n.split("/"))>=3}),
                assetCount=sum(n.startswith("assets/") for n in names))
    return data


def analyze_set(paths):
    paths=[Path(p) for p in paths]
    require(1<=len(paths)<=128,"Expected 1-128 APKs")
    require(all(p.is_file() and not p.is_symlink() and p.suffix.lower()==".apk" for p in paths),"Expected regular .apk files")
    require(len({p.name for p in paths})==len(paths),"Duplicate APK filename")
    require(sum(p.stat().st_size for p in paths)<=4*1024*1024*1024,"APK set exceeds 4 GiB cap")
    parts=[inspect_apk(p) for p in paths]
    bases=[p for p in parts if p["splitName"] is None]
    require(len(bases)==1,"Expected exactly one base APK manifest")
    base=bases[0]
    require(all(p["packageName"]==base["packageName"] for p in parts),"Mixed package names")
    require(all(p["versionCode"]==base["versionCode"] for p in parts),"Mixed version codes")
    require(len({p["versionName"] for p in parts if p["versionName"] is not None})<=1, "Mixed version names")
    splits=[p["splitName"] for p in parts if p["splitName"] is not None]
    require(len(splits)==len(set(splits)),"Duplicate split name")
    require(len({p["sha256"] for p in parts})==len(parts),"Duplicate APK digest")
    missing=set()
    for p in parts:
        missing.update(set(p["usesSplits"])-set(splits))
        if p["configForSplit"] and p["configForSplit"] not in splits:
            missing.add(p["configForSplit"])
    parts.sort(key=lambda p:(p["splitName"] is not None,p["splitName"] or ""))
    return {"schemaVersion":"1.0","status":"partial" if missing else "consistent_metadata",
            "packageName":base["packageName"],"versionCode":base["versionCode"],"versionName":base["versionName"],
            "baseFile":base["file"],"apkCount":len(parts),"splitCount":len(splits),"parts":parts,
            "missingDeclaredSplits":sorted(missing),"totalBytes":sum(p["sizeBytes"] for p in parts),
            "dexCount":sum(p["dexCount"] for p in parts),"nativeLibraryCount":sum(p["nativeLibraryCount"] for p in parts),
            "assetCount":sum(p["assetCount"] for p in parts),"abis":sorted({a for p in parts for a in p["abis"]}),
            "declaredPermissions":sorted({a for p in parts for a in p["permissions"]}),
            "componentCountsByPackagePart":{p["file"]:p["componentCounts"] for p in parts},
            "limitations":["Matches manifest package/version only; APK signatures not verified.",
              "Installed/local parts do not prove completeness of on-demand features or resources for other devices.",
              "Counts are per APK and aggregated; shared entries may repeat.",
              "Permissions are declarations, not grants or behavior. No runtime or server analysis."]}
