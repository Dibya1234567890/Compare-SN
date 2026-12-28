from __future__ import print_function, division

try: 
    import urllib2
    from urllib import quote as _quote
except ImportError:  
    import urllib.request as urllib2
    import urllib.error as _urllib_error
    urllib2.HTTPError = _urllib_error.HTTPError
    from urllib.parse import quote as _quote

from compat import to_native

DEFAULT_URL = "http://10.64.98.148/Bobcat.ashx"
_URL_SAFE = "!#$%&'()*+,-./:;=?@[]_~"


def _make_url(sfc_url):
    try:
        return _quote(to_native(sfc_url), safe=_URL_SAFE)
    except Exception:
        return DEFAULT_URL


class HttpRequest(object):

    def get(self, sfc_url):
        print(sfc_url)

        url = _make_url(sfc_url)

        req = (url, None, None) 

        return self._request(req)

    def post(self, sfc_url, params):
        url = _make_url(sfc_url)

        req = (url, "POST", {"Content-Type": "application/x-www-form-urlencoded"})

        return self._request(req)

    def _request(self, req):
        http_state = 0
        message = ""
        url, method, headers = req

        try:
            body = b"" if method == "POST" else None
            request = urllib2.Request(url, body, headers or {})
            try:
                response = urllib2.urlopen(request, timeout=3.0)
                try:
                    http_state = response.getcode()
                    data = response.read()
                finally:
                    response.close()
            except urllib2.HTTPError as http_error:
                http_state = http_error.code
                data = http_error.read()
            message = to_native(data)
        except Exception as error:  
            message = "Optional(%s)" % error

        return (http_state, message)
