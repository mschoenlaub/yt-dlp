from .common import InfoExtractor
from ..utils import (
    ExtractorError,
    int_or_none,
    js_to_json,
    parse_filesize,
    parse_qs,
    parse_resolution,
    str_or_none,
    update_url_query,
    url_basename,
    urlencode_postdata,
    urljoin,
)
from ..utils.traversal import traverse_obj


class ZoomIE(InfoExtractor):
    IE_NAME = 'zoom'
    _VALID_URL = r'(?P<base_url>https?://(?:[^.]+\.)?zoom\.us/)rec(?:ording)?/(?P<type>play|share)/(?P<id>[\w.-]+)'
    _TESTS = [{
        'url': 'https://economist.zoom.us/rec/play/dUk_CNBETmZ5VA2BwEl-jjakPpJ3M1pcfVYAPRsoIbEByGsLjUZtaa4yCATQuOL3der8BlTwxQePl_j0.EImBkXzTIaPvdZO5',
        'expected_exception': 'ExtractorError',
    }, {
        'url': 'https://ffgolf.zoom.us/rec/play/qhEhXbrxq1Zoucx8CMtHzq1Z_2YZRPVCqWK_K-2FkEGRsSLDeOX8Tu4P6jtjZcRry8QhIbvKZdtr4UNo.QcPn2debFskI9whJ',
        'expected_exception': 'ExtractorError',
    }, {
        # share URL
        'url': 'https://us02web.zoom.us/rec/share/xy3fc7v_tJtG1z3mniUegqqPJi0F4dHOCKpWaDyazFjUNYYQcya79P9bYnurG9db.-jjBDGwBG5WirT5B',
        'info_dict': {
            'id': 'xy3fc7v_tJtG1z3mniUegqqPJi0F4dHOCKpWaDyazFjUNYYQcya79P9bYnurG9db.-jjBDGwBG5WirT5B',
            'ext': 'mp4',
            'title': 'QBY TOWN BOARD MEETING MONDAY MAY 18 2026 7 PM',
            'duration': 4846,
        },
        'params': {
            'videopassword': '8t+kT4^B',
        },
    }, {
        # view_with_share URL
        'url': 'https://cityofdetroit.zoom.us/rec/share/VjE-5kW3xmgbEYqR5KzRgZ1OFZvtMtiXk5HyRJo5kK4m5PYE6RF4rF_oiiO_9qaM.UTAg1MI7JSnF3ZjX',
        'md5': 'bdc7867a5934c151957fb81321b3c024',
        'info_dict': {
            'id': 'VjE-5kW3xmgbEYqR5KzRgZ1OFZvtMtiXk5HyRJo5kK4m5PYE6RF4rF_oiiO_9qaM.UTAg1MI7JSnF3ZjX',
            'ext': 'mp4',
            'title': 'February 2022 Detroit Revenue Estimating Conference',
            'duration': 7299,
            'formats': 'mincount:3',
        },
    }]

    def _get_page_data(self, webpage, video_id):
        return self._search_json(
            r'window\.__data__\s*=', webpage, 'data', video_id, transform_source=js_to_json)

    def _validate_passcode(self, base_url, video_id, validation_id, password, is_meeting, action):
        endpoint = 'rec/validate_meet_passwd' if is_meeting else 'rec/validate_passwd'
        validation = self._download_json(
            base_url + endpoint, video_id, 'Validating passcode', 'Wrong passcode',
            data=urlencode_postdata({
                'id': validation_id,
                'passwd': password,
                'action': action or 'viewdetailpage',
            }))
        if not validation.get('status'):
            raise ExtractorError(validation.get('errorMessage') or 'Wrong passcode', expected=True)

    def _require_password(self):
        password = self.get_param('videopassword')
        if not password:
            raise ExtractorError(
                'This video is protected by a passcode, use the --video-password option', expected=True)
        return password

    def _get_real_webpage(self, url, base_url, video_id, url_type):
        webpage = self._download_webpage(url, video_id, note=f'Downloading {url_type} webpage')

        page_data = self._get_page_data(webpage, video_id)
        if page_data.get('componentName') == 'need-password':
            password = self._require_password()
            validation_id = page_data.get('meeting_id') or page_data.get('meetingId')
            if not validation_id:
                raise ExtractorError('Unable to extract validation ID from passcode page')
            self._validate_passcode(
                base_url, video_id, validation_id, password,
                is_meeting=page_data.get('useWhichPasswd') == 'meeting',
                action=page_data.get('action'))
            return self._download_webpage(url, video_id, note=f'Re-downloading {url_type} webpage')

        try:
            form = self._form_hidden_inputs('password_form', webpage)
        except ExtractorError:
            return webpage

        password = self._require_password()
        is_meeting = form.get('useWhichPasswd') == 'meeting'
        self._validate_passcode(
            base_url, video_id,
            form[('meet' if is_meeting else 'file') + 'Id'], password,
            is_meeting=is_meeting, action=form.get('action'))
        return self._download_webpage(url, video_id, note=f'Re-downloading {url_type} webpage')

    def _fetch_share_info(self, base_url, meeting_id, video_id, note):
        return self._download_json(
            f'{base_url}nws/recording/1.0/play/share-info/{meeting_id}',
            video_id, note=note)['result']

    def _real_extract(self, url):
        base_url, url_type, video_id = self._match_valid_url(url).group('base_url', 'type', 'id')
        query = {}
        start_params = traverse_obj(url, {'startTime': ({parse_qs}, 'startTime', -1)})

        if url_type == 'share':
            webpage = self._get_real_webpage(url, base_url, video_id, 'share')
            meeting_id = self._get_page_data(webpage, video_id).get('meetingId')
            if not meeting_id:
                raise ExtractorError('Unable to extract meeting ID')
            share_info = self._fetch_share_info(
                base_url, meeting_id, video_id, 'Downloading share info JSON')

            if share_info.get('componentName') == 'need-password':
                password = self._require_password()
                self._validate_passcode(
                    base_url, video_id, share_info['meetingId'], password,
                    is_meeting=share_info.get('useWhichPasswd') == 'meeting',
                    action=share_info.get('action'))
                share_info = self._fetch_share_info(
                    base_url, meeting_id, video_id, 'Re-downloading share info JSON')

            url = update_url_query(urljoin(base_url, share_info['redirectUrl']), start_params)
            query['continueMode'] = 'true'

        webpage = self._get_real_webpage(url, base_url, video_id, 'play')
        file_id = self._get_page_data(webpage, video_id).get('fileId')
        if not file_id:
            # When things go wrong, file_id can be empty string
            raise ExtractorError('Unable to extract file ID')

        query.update(start_params)
        data = self._download_json(
            f'{base_url}nws/recording/1.0/play/info/{file_id}', video_id, query=query,
            note='Downloading play info JSON')['result']

        if data.get('componentName'):
            raise ExtractorError(
                data.get('message') or f'Zoom returned componentName={data["componentName"]!r}',
                expected=True)

        subtitles = {}
        for _type in ('transcript', 'cc', 'chapter'):
            if data.get(f'{_type}Url'):
                subtitles[_type] = [{
                    'url': urljoin(base_url, data[f'{_type}Url']),
                    'ext': 'vtt',
                }]

        formats = []

        if data.get('viewMp4Url'):
            formats.append({
                'format_note': 'Camera stream',
                'url': data['viewMp4Url'],
                'width': int_or_none(traverse_obj(data, ('viewResolvtions', 0))),
                'height': int_or_none(traverse_obj(data, ('viewResolvtions', 1))),
                'format_id': 'view',
                'ext': 'mp4',
                'filesize_approx': parse_filesize(str_or_none(traverse_obj(data, ('recording', 'fileSizeInMB')))),
                'preference': 0,
            })

        if data.get('shareMp4Url'):
            formats.append({
                'format_note': 'Screen share stream',
                'url': data['shareMp4Url'],
                'width': int_or_none(traverse_obj(data, ('shareResolvtions', 0))),
                'height': int_or_none(traverse_obj(data, ('shareResolvtions', 1))),
                'format_id': 'share',
                'ext': 'mp4',
                'preference': -1,
            })

        view_with_share_url = data.get('viewMp4WithshareUrl')
        if view_with_share_url:
            formats.append({
                **parse_resolution(self._search_regex(
                    r'_(\d+x\d+)\.mp4', url_basename(view_with_share_url), 'resolution', default=None)),
                'format_note': 'Screen share with camera',
                'url': view_with_share_url,
                'format_id': 'view_with_share',
                'ext': 'mp4',
                'preference': 1,
            })

        return {
            'id': video_id,
            'title': str_or_none(traverse_obj(data, ('meet', 'topic'))),
            'duration': int_or_none(data.get('duration')),
            'subtitles': subtitles,
            'formats': formats,
            'http_headers': {
                'Referer': base_url,
            },
        }
