"""
title: 👤 Faces (PhotoMaker)
description: New images with the face of a person taken from 1–4 of their photos in the conversation (PhotoMaker on SDXL, sd-server via llama-swap). Progress and timings in the chat.
version: 0.3.3
"""


import asyncio
import uuid
import base64
import io
import json
import re
import time
from urllib.parse import quote

import aiohttp
from pydantic import BaseModel, Field

_ADMIN_DEFAULT_ITEM = "⟦faces.default_administrator_decides⟧"
_VERSION_OPTIONS = [
    _ADMIN_DEFAULT_ITEM,
    "⟦faces.v2_closer_likeness_uses_insightface⟧",
    "⟦faces.v1_without_insightface_vaguer_likeness⟧",
]
# style_strength di PhotoMaker: percentuale di passi disegnati SENZA il volto prima di inserirlo.
# Più è alta, più conta lo stile del prompt e meno la somiglianza.
_IDENTITY_OPTIONS = [
    _ADMIN_DEFAULT_ITEM,
    "⟦faces.strong_10_face_counts_more_than⟧",
    "⟦faces.medium_20_balanced_photomaker_value⟧",
    "⟦faces.light_35_more_room_style⟧",
    "⟦faces.minimal_50⟧",
]
_STEP_OPTIONS = [_ADMIN_DEFAULT_ITEM, "⟦faces.6_realvisxl_lightning_fastest⟧", "8", "⟦faces.12_cleaner_twice_time⟧"]
_CFG_OPTIONS = [
    _ADMIN_DEFAULT_ITEM,
    "⟦faces.1_no_negative_prompt_fastest⟧",
    "⟦faces.1_5_uses_negative_prompt_about⟧",
    "2",
    "⟦faces.3_risk_burnt_colours_lightning⟧",
]
_SIZE_OPTIONS = [_ADMIN_DEFAULT_ITEM, "⟦faces.512_draft_sdxl_looks_worse⟧", "⭐ 768", "⟦faces.1024_native_sdxl_about_twice_time⟧"]
_CROP_OPTIONS = [_ADMIN_DEFAULT_ITEM, "⟦faces.yes_crop_each_photo_face⟧", "⟦faces.no_use_whole_photos⟧"]

_IDENTITY_VALUES = {"forte": 10.0, "media": 20.0, "leggera": 35.0, "minima": 50.0}
_NEGATIVE = "(asymmetry, worst quality, low quality, illustration, 3d, 2d, painting, cartoons, sketch), open mouth, blurry, deformed, extra fingers, watermark, text"
_SUBJECTS = ("woman", "man", "girl", "boy", "person", "child", "lady", "guy", "kid", "baby")

_PHASES = {
    "queued": "⟦faces.queued⟧",
    "waiting": "⟦faces.waiting_another_job_finish⟧",
    "preparing": "⟦faces.preparazione⟧",
    "conditioning": "⟦faces.reading_prompt_face⟧",
    "sampling": "⟦faces.drawing⟧",
    "vae_decode": "⟦faces.decoding_image⟧",
    "encoding": "⟦faces.saving_png⟧",
}
_TERMINALS = ("completed", "failed", "cancelled")
_BAR = re.compile(r"\|[#=> .-]*\|\s*(\d+)/(\d+)")


#[[include tools/queue_placeholder.py]]


class FacesError(Exception):
    pass


def _duration(seconds: float) -> str:
    seconds = max(0, int(round(seconds)))
    return f"{seconds} s" if seconds < 60 else f"{seconds // 60}:{seconds % 60:02d}"


def _option_key(value) -> str:
    text = str(value or "").replace("⭐", "").split("·")[0].strip()
    return "" if text.lower().startswith("predefinit") else text


# parola di un menu nella lingua scelta -> parola del codice; vuota se sono le stesse
_MENU_ENTRIES = dict(v.split("=") for v in "⟦faces.default_predefinito_strong_forte_medium⟧".split(";") if v)


def _in_code(entry: str) -> str:
    """La voce di un menu con la prima parola come la conosce il codice: «draft · 448×256» -> «bozza · 448×256»."""
    m = re.match(r"\W*([\w-]+)(?= ·| \(|$)", entry)
    return entry[:m.start(1)] + _MENU_ENTRIES[m.group(1)] + entry[m.end(1):] if m and m.group(1) in _MENU_ENTRIES else entry


def _user_valve(__user__, name: str) -> str:
    valves = (__user__ or {}).get("valves") if isinstance(__user__, dict) else None
    if isinstance(valves, dict):
        return _in_code(str(valves.get(name) or ""))
    return _in_code(str(getattr(valves, name, "") or ""))


def _url_list(value) -> list:
    if value is None:
        return []
    if isinstance(value, str):
        text = value.strip()
        if text.startswith("["):
            try:
                value = json.loads(text)
            except ValueError:
                value = [text]
        else:
            value = [text] if text else []
    if not isinstance(value, (list, tuple)):
        value = [value]
    return [str(v).strip() for v in value if isinstance(v, (str, int)) and str(v).strip()]


def _prompt_with_img(prompt: str, subject: str) -> str:
    """Il prompt con "img" subito dopo il soggetto: se c'è già lo si lascia, se c'è il soggetto si aggiunge
    dopo la sua prima occorrenza, altrimenti si mette davanti "a <soggetto> img, "."""
    text = str(prompt or "").strip()
    if re.search(r"\bimg\b", text):
        return text
    words = [str(subject or "").strip().lower()] if str(subject or "").strip() else []
    for word in words + list(_SUBJECTS):
        m = re.search(rf"\b{re.escape(word)}\b", text, flags=re.I)
        if m:
            return text[: m.end()] + " img" + text[m.end():]
    subject = (words[0] if words else "person").split()[-1]
    return f"a {subject} img, {text}"


def _open(data: bytes):
    from PIL import Image, ImageOps

    image = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
    return image.convert("RGB")


def _jpeg_b64(image, max_side: int = 1536) -> str:
    from PIL import Image

    if max(image.size) > max_side:
        image = image.copy()
        image.thumbnail((max_side, max_side), Image.LANCZOS)
    output = io.BytesIO()
    image.save(output, format="JPEG", quality=95)
    return base64.b64encode(output.getvalue()).decode("ascii")


class Tools:
    class Valves(BaseModel):
        llama_swap_url: str = Field(title="⟦faces.llama_swap_address⟧", default="@@LLAMA_OWUI@@", description="⟦faces.llama_swap_address_seen_open_webui⟧")
        llama_swap_api_key: str = Field(title="⟦faces.llama_swap_key⟧", default="", description="⟦faces.llama_swap_api_key_empty_one⟧")
        entry: str = Field(title="⟦faces.llama_swap_entry⟧", default="img-photomaker", description="⟦faces.llama_swap_entry_face_service_servizio⟧")
        version: str = Field(title="⟦faces.default_version⟧", default="v2", description="⟦faces.v2_insightface_v1_when_user_does⟧")
        identity: float = Field(title="⟦faces.default_likeness⟧", default=20.0, description="⟦faces.default_style_strength_10_more_faithful⟧")
        steps: int = Field(title="⟦faces.default_steps⟧", default=6, description="⟦faces.default_steps_realvisxl_lightning_6⟧")
        cfg: float = Field(title="⟦faces.default_cfg⟧", default=1.5, description="⟦faces.default_cfg_1_no_negative_prompt⟧")
        size: int = Field(title="⟦faces.default_size⟧", default=768, description="⟦faces.default_side_pixels_square_image_other⟧")
        negative: str = Field(title="⟦faces.negative_prompt⟧", default=_NEGATIVE, description="⟦faces.negative_prompt_used_when_cfg_above⟧")
        max_photos: int = Field(title="⟦faces.face_photos_maximum⟧", default=4, description="⟦faces.maximum_number_face_photos_used_others⟧")
        poll_interval: float = Field(title="⟦faces.check_interval⟧", default=1.0, description="⟦faces.how_often_seconds_ask_job_status⟧")
        status_interval: float = Field(title="⟦faces.status_line_interval⟧", default=5.0, description="⟦faces.how_often_seconds_update_status_line⟧")
        timeout: int = Field(title="⟦faces.maximum_time⟧", default=3600, description="⟦faces.maximum_time_seconds_image_start_included⟧")
        loading_timeout: int = Field(title="⟦faces.maximum_loading_time⟧", default=900, description="⟦faces.maximum_time_seconds_starting_service⟧")

    class UserValves(BaseModel):
        version: str = Field(title="⟦faces.version⟧", default=_ADMIN_DEFAULT_ITEM, description="⟦faces.photomaker_version_recommended⟧", json_schema_extra={"enum": _VERSION_OPTIONS})
        identity: str = Field(title="⟦faces.face_likeness⟧", default=_ADMIN_DEFAULT_ITEM, description="⟦faces.how_closely_face_must_match_compared⟧", json_schema_extra={"enum": _IDENTITY_OPTIONS})
        steps: str = Field(title="⟦faces.steps_2⟧", default=_ADMIN_DEFAULT_ITEM, description="⟦faces.drawing_steps⟧", json_schema_extra={"enum": _STEP_OPTIONS})
        cfg: str = Field(title="⟦faces.prompt_strength_cfg⟧", default=_ADMIN_DEFAULT_ITEM, description="⟦faces.prompt_strength_cfg_2⟧", json_schema_extra={"enum": _CFG_OPTIONS})
        size: str = Field(title="⟦faces.size⟧", default=_ADMIN_DEFAULT_ITEM, description="⟦faces.side_square_image_pixels⟧", json_schema_extra={"enum": _SIZE_OPTIONS})
        crop: str = Field(title="⟦faces.crop_face⟧", default=_ADMIN_DEFAULT_ITEM, description="⟦faces.crop_photos_face_before_using_them⟧", json_schema_extra={"enum": _CROP_OPTIONS})

    def __init__(self):
        self.valves = self.Valves()

    async def generate_image_with_face(
        self,
        prompt: str,
        face_image_urls: list[str] = None,
        subject: str = "person",
        size: str = "",
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __chat_id__=None,
        __message_id__=None,
        __metadata__=None,
    ) -> str:
        """New photo-realistic image of a real person keeping their face, from 1-4 photos of them in the chat (PhotoMaker, a few minutes): new scene, outfit or style. For simple edits of one photo use edit_image. Call once per image.

        :param prompt: In English, the subject followed by "img", e.g. "a woman img as an astronaut, cinematic photo".
        :param face_image_urls: Photo urls of the same person from the chat; [] = the latest message with images.
        :param subject: woman, man, girl, boy or person.
        :param size: Optional WIDTHxHEIGHT, e.g. "832x1216".
        """
        v = self.valves
        start = time.monotonic()
        status, show_file = self._emitters(__event_emitter__)
        try:
            if not str(prompt or "").strip():
                raise FacesError("⟦faces.image_description_prompt_missing⟧")
            user = self._user(__user__)
            photo, photo_note = await self._photo(_url_list(face_image_urls), __request__, user, __metadata__, __chat_id__, __message_id__, max(1, int(v.max_photos)))

            version = _option_key(_user_valve(__user__, "version")) or str(v.version or "v2")
            version = version if version in ("v1", "v2") else "v2"
            identity = _IDENTITY_VALUES.get(_option_key(_user_valve(__user__, "identity")), float(v.identity))
            steps = int(_number(_option_key(_user_valve(__user__, "steps"))) or v.steps)
            cfg = float(_number(_option_key(_user_valve(__user__, "cfg"))) or v.cfg)
            side = int(_number(_option_key(_user_valve(__user__, "size"))) or v.size)
            crop = _option_key(_user_valve(__user__, "crop")) != "no"
            m = re.match(r"^\s*(\d{3,4})\s*[x×*]\s*(\d{3,4})\s*$", str(size or ""))
            width, height = (int(m.group(1)), int(m.group(2))) if m else (side, side)
            width, height = max(256, width // 64 * 64), max(256, height // 64 * 64)

            text = _prompt_with_img(prompt, subject)
            body = {
                "version": version,
                "prompt": text,
                "negative_prompt": str(v.negative or ""),
                "images": [await asyncio.to_thread(_jpeg_b64, f) for f in photo],
                "width": width,
                "height": height,
                "steps": max(1, steps),
                "cfg": max(1.0, cfg),
                "style_strength": max(0.0, min(100.0, identity)),
                "seed": -1,
                "crop": crop,
            }
            label = f"PhotoMaker {version}, {width}×{height}, {len(photo)} " + ("⟦faces.photo⟧" if len(photo) == 1 else "⟦faces.photos⟧")

            base, headers = await self._llama_swap()
            root = f"{base}/upstream/{quote(str(v.entry or 'img-photomaker'), safe='')}"
            deadline = start + max(120, int(v.timeout))
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=120), headers=headers) as session, _QueuePlaceholder(session, base, root, "/photomaker/jobs") as placeholder:
                wait = await placeholder.wait_turn(status, label)
                start += wait
                deadline += wait
                info, loading = await self._load(session, base, root, status, label, placeholder)
                if version not in (info.get("versions") or []):
                    if version == "v2" and "v1" in (info.get("versions") or []):
                        photo_note = "; ".join(x for x in (photo_note, "PhotoMaker v2 is not available on the server (InsightFace missing): v1 was used") if x)
                        body["version"] = version = "v1"
                    else:
                        raise FacesError(f"⟦faces.photomaker_not_available_server|version=version|info=info.get('insightface_error') or "⟦faces.missing_file⟧"⟧")
                job = await self._json(session, "POST", f"{root}/photomaker/jobs", body)
                job_id = str(job.get("id") or "")
                if not job_id:
                    raise FacesError(f"⟦faces.face_service_did_not_accept_job|json=json.dumps(job)[:200]⟧")
                note = [photo_note] + list(job.get("note") or [])
                final_job, phase_times, n_steps = await self._follow(session, root, job_id, label, start, deadline, status)

            media = ((final_job.get("result") or {}).get("media") or [])
            png = b""
            for media_entry in media:
                if str(media_entry.get("mime_type", "")).startswith("image/") and media_entry.get("b64_json"):
                    png = base64.b64decode(media_entry["b64_json"])
                    break
            if not png:
                raise FacesError("⟦faces.sd_server_finished_but_did_not⟧")

            images, files = await self._save(__request__, user, png, text, width, height, __chat_id__, __message_id__)
            await show_file(files)
            total = time.monotonic() - start
            parts = ["⟦faces.service_already_running⟧" if loading is None else f"⟦faces.startup|duration=_duration(loading)⟧"]
            if "sampling" in phase_times and n_steps:
                parts.append(f"⟦faces.steps|n=n_steps|duration=_duration(phase_times['sampling'])⟧")
            other = sum(s for f, s in phase_times.items() if f != "sampling")
            if other >= 1:
                parts.append(f"⟦faces.other|duration=_duration(other)⟧")
            await status(f"⟦faces.image_face_ready|duration=_duration(total)|label=label⟧" + " · ".join(parts), finished=True)
            note = [n for n in note if n]
            return json.dumps(
                {
                    "status": "success",
                    "message": "The image is already visible in chat, with times in the status line above it. Reply briefly; do not create links or markdown images.",
                    "images": images,
                    "photomaker": version,
                    "prompt_used": text,
                    "size": f"{width}x{height}",
                    "seed": job.get("seed"),
                    **({"notes": "; ".join(note)} if note else {}),
                    "times_seconds": {"total": round(total, 1), **{k: round(s, 1) for k, s in phase_times.items()}},
                },
                ensure_ascii=False,
            )
        except FacesError as error:
            message = str(error)
        except asyncio.CancelledError:
            await status(f"⟦faces.image_face_stopped_after|duration=_duration(time.monotonic() - start)⟧", finished=True)
            raise
        except Exception as error:
            message = f"⟦faces.unexpected_error|type=type(error).__name__|error=error⟧"
        await status(f"⟦faces.image_face_not_generated|message=message⟧", finished=True)
        return json.dumps({"error": message, "instructions": "Tell the user in their language; do not retry on your own."}, ensure_ascii=False)

    # ------------------------------------------------------------------
    @staticmethod
    def _emitters(__event_emitter__):
        async def status(description: str, finished: bool = False):
            if __event_emitter__:
                try:
                    await __event_emitter__({"type": "status", "data": {"description": description, "done": finished, "hidden": False}})
                except Exception:
                    pass

        async def show_file(files):
            if __event_emitter__:
                try:
                    await __event_emitter__({"type": "chat:message:files", "data": {"files": files}})
                except Exception:
                    pass

        return status, show_file

    @staticmethod
    def _user(__user__):
        if not __user__:
            return None
        from open_webui.models.users import UserModel

        return UserModel(**{k: val for k, val in dict(__user__).items() if k != "valves"})

    async def _llama_swap(self):
        base = re.sub(r"/v1$", "", str(self.valves.llama_swap_url or "").strip().rstrip("/"))
        key = str(self.valves.llama_swap_api_key or "").strip()
        if not key:
            try:
                from open_webui.models.config import Config

                values = await Config.get_many("openai.api_base_urls", "openai.api_keys")
                for address, k in zip(values.get("openai.api_base_urls") or [], values.get("openai.api_keys") or []):
                    if re.sub(r"/v1$", "", str(address).strip().rstrip("/")) == base:
                        key = str(k or "")
            except Exception:
                pass
        return base, ({"Authorization": f"Bearer {key}"} if key else {})

    @staticmethod
    def _saved_chat(chat_id) -> bool:
        try:
            from open_webui.utils.chat_id import is_saved_chat_id

            return is_saved_chat_id(chat_id)
        except Exception:
            return False

    async def _save(self, request, user, png: bytes, prompt: str, width: int, height: int, chat_id, message_id):
        from open_webui.models.chats import Chats
        from open_webui.routers.images import upload_image

        _, image = await upload_image(request, png, "image/png", {"model": "photomaker", "prompt": prompt, "size": f"{width}x{height}"}, user)
        files = [{"type": "image", **image}]
        if self._saved_chat(chat_id) and message_id:
            in_db = await Chats.add_message_files_by_id_and_message_id(chat_id, message_id, files)
            if in_db is not None:
                files = in_db
        return [image], files

    async def _image_from_url(self, request, user, metadata, url: str):
        from open_webui.routers.images import load_url_image

        bad_written = re.search(r"api/v1/files/([A-Za-z0-9_-]+)", url)
        if bad_written and not url.startswith(("http://", "https://", "data:", "/api/v1/files/")):
            url = f"/api/v1/files/{bad_written.group(1)}/content"
        resolved = await load_url_image(url, user)
        if not isinstance(resolved, str) or not resolved.startswith("data:") or "," not in resolved:
            raise ValueError("⟦faces.no_image⟧")
        return await asyncio.to_thread(_open, base64.b64decode(resolved.split(",", 1)[1]))

    @staticmethod
    async def _conversation_images(chat_id, message_id, metadata) -> list:
        try:
            from open_webui.models.chats import Chats
            from open_webui.utils.chat_id import is_saved_chat_id
            from open_webui.utils.middleware import get_images_from_messages
            from open_webui.utils.misc import get_message_list

            if not is_saved_chat_id(chat_id):
                return []
            map_ = await Chats.get_messages_map_by_chat_id(chat_id) or {}
            for final_message_id in (message_id, (metadata or {}).get("user_message_id")):
                messages = get_message_list(map_, final_message_id) if final_message_id else []
                if messages:
                    return [[u for u in group if u] for group in get_images_from_messages(messages)]
        except Exception:
            pass
        return []

    async def _photo(self, urls, request, user, metadata, chat_id, message_id, max_: int):
        photo, note = [], []
        for url in urls:
            try:
                photo.append(await self._image_from_url(request, user, metadata, url))
            except Exception:
                pass
        if urls and 0 < len(photo) < len(urls):
            note.append(f"{len(urls) - len(photo)} of the {len(urls)} photos could not be read")
        if not photo:
            for group in await self._conversation_images(chat_id, message_id, metadata):
                for url in group:
                    try:
                        photo.append(await self._image_from_url(request, user, metadata, str(url)))
                    except Exception:
                        pass
                if photo:
                    break
            if photo and urls:
                note.append("the given photo URLs could not be read: the photos of the most recent message with images were used")
        if not photo:
            raise FacesError("⟦faces.conversation_i_find_no_photos_person⟧")
        if len(photo) > max_:
            note.append(f"only the first {max_} of {len(photo)} photos were used")
            photo = photo[:max_]
        return photo, "; ".join(note)

    async def _json(self, session, method: str, url: str, body=None, reading=None):
        options = {"timeout": aiohttp.ClientTimeout(total=None, sock_connect=10, sock_read=reading)} if reading else {}
        try:
            async with session.request(method, url, json=body, **options) as reply:
                text = await reply.text()
                if reply.status >= 400:
                    try:
                        detail = json.loads(text).get("error")
                        if isinstance(detail, dict):
                            detail = detail.get("message")
                    except Exception:
                        detail = text[:200]
                    if reply.status == 401:
                        detail = "⟦faces.api_key_refused_llama_swap_api⟧"
                    raise FacesError(f"HTTP {reply.status}: {detail}")
                return json.loads(text) if text.strip() else {}
        except aiohttp.ClientError as error:
            raise FacesError(f"⟦faces.llama_swap_unreachable|type=type(error).__name__⟧") from None
        except asyncio.TimeoutError:
            raise FacesError("⟦faces.llama_swap_did_not_answer_time⟧") from None

    async def _load(self, session, base, root, status, label, placeholder=None):
        startup = time.monotonic()
        request = asyncio.ensure_future(self._json(session, "GET", f"{root}/photomaker/info", reading=max(60, int(self.valves.loading_timeout))))
        done, _ = await asyncio.wait({request}, timeout=1.5)
        if request in done:
            return request.result(), None
        try:
            while True:
                if placeholder is not None and await placeholder.is_waiting():
                    await status(f"⟦faces.face_queued_waiting_another_generation|label=label|duration=_duration(time.monotonic() - startup)⟧")
                else:
                    await status(f"⟦faces.face_starting_face_service|label=label|duration=_duration(time.monotonic() - startup)⟧")
                done, _ = await asyncio.wait({request}, timeout=max(1.0, float(self.valves.status_interval) / 2))
                if request in done:
                    return request.result(), time.monotonic() - startup
        except asyncio.CancelledError:
            request.cancel()
            raise

    async def _follow(self, session, root, job_id, label, start, deadline, status):
        v = self.valves
        phases, current_phase, start_phase = {}, None, 0.0
        total_steps, last, next_, errors = 0, "", 0.0, 0
        try:
            while True:
                if time.monotonic() >= deadline:
                    raise FacesError(f"⟦faces.maximum_time_exceeded_job_cancelled|duration=_duration(deadline - start)⟧")
                try:
                    job = await self._json(session, "GET", f"{root}/photomaker/jobs/{job_id}")
                    errors = 0
                except FacesError as error:
                    if "HTTP 404" in str(error):
                        raise FacesError("⟦faces.face_service_was_closed_middle_job⟧") from None
                    errors += 1
                    if errors >= 5:
                        raise
                    await asyncio.sleep(1)
                    continue
                condition = str(job.get("status") or "")
                p = job.get("progress") or {}
                phase = str(p.get("stage") or condition or "")
                elapsed = int(p.get("elapsed_ms") or 0) / 1000.0
                this_start = elapsed - int(p.get("stage_elapsed_ms") or 0) / 1000.0
                if phase and phase != current_phase:
                    if current_phase is not None:
                        phases[current_phase] = phases.get(current_phase, 0.0) + max(0.0, this_start - start_phase)
                    current_phase, start_phase = phase, this_start
                if phase == "sampling" and p.get("total"):
                    total_steps = max(total_steps, int(p["total"]))
                if condition in _TERMINALS:
                    if current_phase is not None and condition == "completed":
                        phases[current_phase] = phases.get(current_phase, 0.0) + max(0.0, elapsed - start_phase)
                    if condition == "failed":
                        e = job.get("error") or {}
                        raise FacesError(f"sd-server: {e.get('message') if isinstance(e, dict) else e}")
                    if condition == "cancelled":
                        raise FacesError("⟦faces.job_was_cancelled⟧")
                    return job, {k: s for k, s in phases.items() if k not in ("queued", "waiting")}, total_steps
                description = _PHASES.get(phase, phase or "⟦faces.running⟧")
                if phase == "sampling" and p.get("total"):
                    description += f"⟦faces.step|min=min(int(p.get('completed') or 0) + 1, int(p['total']))|p=p['total']⟧"
                now = time.monotonic()
                if description != last or now >= next_:
                    await status(f"⟦faces.face|label=label|description=description|duration=_duration(now - start)⟧")
                    last, next_ = description, now + max(2.0, float(v.status_interval))
                await asyncio.sleep(max(0.3, float(v.poll_interval)))
        except (FacesError, asyncio.CancelledError):
            try:
                await asyncio.shield(self._json(session, "POST", f"{root}/photomaker/jobs/{job_id}/cancel", {}, reading=5))
            except Exception:
                pass
            raise


def _number(value) -> float:
    m = re.search(r"\d+(?:[.,]\d+)?", str(value if value is not None else ""))
    return float(m.group(0).replace(",", ".")) if m else 0.0
