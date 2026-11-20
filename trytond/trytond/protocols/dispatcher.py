# -*- coding: utf-8 -*-
# This file is part of Tryton.  The COPYRIGHT file at the top level of
# this repository contains the full copyright notices and license terms.
import ctypes
import logging
import pydoc
import threading
import time

from trytond import __series__, backend, config, security
from trytond.exceptions import (
    ConcurrencyException, LoginException, RateLimitException, TimeOutException,
    UserError, UserWarning)
from trytond.rpc import RPCReturnException
from trytond.tools import is_instance_method
from trytond.tools.logging import format_args
from trytond.transaction import Transaction, TransactionError
from trytond.worker import run_task
from trytond.wsgi import app

from .wrappers import (
    TRYTON_SESSION_COOKIE, HTTPStatus, Response, abort, add_auth_cookies,
    decode_session_cookie, remove_auth_cookies, with_pool)

__all__ = ['register_authentication_service']

logger = logging.getLogger(__name__)


@app.route('/<string:database_name>/rpc/', methods=['POST'])
def rpc(request, database_name):
    methods = {
        'common.db.login': login,
        'common.db.logout': logout,
        'common.db.reset_password': reset_password,
        'system.listMethods': list_method,
        'system.methodHelp': help_method,
        'system.methodSignature': lambda *a: 'signatures not supported',
        }
    return methods.get(request.rpc_method, _dispatch)(
        request, database_name, *request.rpc_params)


def login(request, database_name, user, parameters, language=None):
    context = {
        'language': language,
        '_request': request.context,
        }
    if not isinstance(user, str):
        abort(HTTPStatus.BAD_REQUEST, "user argument must be a string")
    try:
        session = security.login(
            database_name, user, parameters, context=context)
        code = HTTPStatus.UNAUTHORIZED
    except backend.DatabaseOperationalError:
        logger.error('fail to connect to %s', database_name, exc_info=True)
        abort(HTTPStatus.NOT_FOUND)
    except RateLimitException:
        session = None
        code = HTTPStatus.TOO_MANY_REQUESTS
    if not session:
        abort(code)
    allow_subscribe = config.getboolean(
        'bus', 'allow_subscribe', default=False)
    bus_url_host = config.get('bus', 'url_host', default=request.host_url)
    return (*session, bus_url_host if allow_subscribe else None)


@app.auth_required
def logout(request, database_name):
    auth = request.authorization
    security.logout(
        database_name, auth.get('userid'), auth.get('session'),
        context={'_request': request.context})


@app.route('/<string:database_name>/session/login', methods=['POST'])
def login_w_cookies(request, database_name):
    user_id, token, bus_url_host = login(
        request, database_name, *request.json['params'])
    response = app.make_response(request, (user_id, bus_url_host))
    add_auth_cookies(
        response, database_name, request.json['params'][0], str(user_id),
        token, secure=request.is_secure)
    return response


@app.route('/<string:database_name>/session/logout', methods=['POST'])
def logout_w_cookies(request, database_name):
    cookie = request.cookies.get(TRYTON_SESSION_COOKIE)
    _, user_id, token = decode_session_cookie(cookie)
    security.logout(
        database_name, user_id, token, context={'_request': request.context})
    response = app.make_response(request, None)
    remove_auth_cookies(response, database_name, secure=request.is_secure)
    return response


def reset_password(request, database_name, user, language=None):
    authentications = config.get(
        'session', 'authentications', default='password').split(',')
    if not any('password' in m.split('+') for m in authentications):
        abort(HTTPStatus.FORBIDDEN)
    context = {
        'language': language,
        '_request': request.context,
        }
    if not isinstance(user, str):
        abort(HTTPStatus.BAD_REQUEST, "user argument must be a string")
    try:
        security.reset_password(database_name, user, context=context)
    except backend.DatabaseOperationalError:
        logger.error('fail to connect to %s', database_name, exc_info=True)
        abort(HTTPStatus.NOT_FOUND)
    except RateLimitException:
        abort(HTTPStatus.TOO_MANY_REQUESTS)


@app.route('/rpc/', methods=['POST'])
def root(request, *args):
    methods = {
        'common.server.version': lambda *a: __series__,
        'common.db.list': db_list,
        'common.authentication.services': authentication_services,
        }
    return methods[request.rpc_method](request, *request.rpc_params)


@app.route('/', methods=['OPTIONS'])
@app.route('/<path:path>', methods=['OPTIONS'])
def options(request, path=None):
    return Response(status=HTTPStatus.NO_CONTENT)


@app.route('/<db>/r/<path:path>')
def start_pool(request, db, path=None):
    from trytond.pool import Pool

    if db not in _db_list(request):
        abort(HTTPStatus.NOT_FOUND)
    elif db not in Pool.database_list():
        pool = Pool(db)
        with Transaction().start(db, 0, readonly=True):
            pool.init()

        return app.dispatch_request(request)
    else:
        abort(HTTPStatus.NOT_FOUND)


def db_exist(request, database_name):
    try:
        backend.Database(database_name).connect()
        return True
    except Exception:
        return False


def _db_list(request):
    context = {'_request': request.context}
    hostname = config.get_hostname(request.host)
    with Transaction().start(
            None, 0, context=context, readonly=True, close=True,
            ) as transaction:
        return transaction.database.list(hostname=hostname)


def db_list(request, *args):
    if not config.getboolean('database', 'list'):
        abort(HTTPStatus.FORBIDDEN)
    return _db_list(request)


def authentication_services(request):
    return _AUTHENTICATION_SERVICES


def register_authentication_service(name, url, icon=None):
    _AUTHENTICATION_SERVICES.append({
            'name': name,
            'url': url,
            'icon': icon,
            })


_AUTHENTICATION_SERVICES = []


@app.auth_required
@with_pool
def list_method(request, pool):
    methods = []
    for type in ('model', 'wizard', 'report'):
        for object_name, obj in pool.iterobject(type=type):
            for method in obj.__rpc__:
                methods.append(type + '.' + object_name + '.' + method)
    return methods


def get_object_method(request, pool):
    method = request.rpc_method
    type, _ = method.split('.', 1)
    name = '.'.join(method.split('.')[1:-1])
    method = method.split('.')[-1]
    return pool.get(name, type=type), method


@app.auth_required
@with_pool
def help_method(request, pool):
    obj, method = get_object_method(request, pool)
    return pydoc.getdoc(getattr(obj, method))


@app.auth_required
@with_pool
def _dispatch(request, pool, *args, **kwargs):
    obj, method = get_object_method(request, pool)
    if method in obj.__rpc__:
        rpc = obj.__rpc__[method]
    else:
        abort(HTTPStatus.FORBIDDEN)

    user = request.user_id
    if request.session:
        username = request.session.username
        session = request.session.token
    elif request.authorization:
        username = request.authorization.username
        session = None
    if isinstance(username, bytes):
        username = username.decode('utf-8')

    if rpc.fresh_session and session:
        context = {'_request': request.context}
        if not security.check_timeout(
                pool.database_name, user, session, context=context):
            abort(HTTPStatus.UNAUTHORIZED)

    log_message = '%s.%s%s from %s@%s%s in %i ms'
    log_args = (
        obj.__name__, method,
        format_args(args, kwargs, logger.isEnabledFor(logging.DEBUG)),
        username, request.remote_addr, request.path)

    def raise_timeout(ident):
        ctypes.pythonapi.PyThreadState_SetAsyncExc(
            ctypes.c_ulong(ident), ctypes.py_object(TimeOutException))

    def duration():
        return (time.monotonic() - started) * 1000
    started = time.monotonic()

    retry = config.getint('database', 'retry')
    count = 0
    transaction_extras = {}
    timer = None
    while True:
        if timer is not None:
            timer.cancel()
        if count:
            time.sleep(0.02 * count)
        with Transaction().start(
                pool.database_name, user,
                readonly=rpc.readonly, timeout=rpc.timeout,
                **transaction_extras) as transaction:
            if rpc.timeout:
                timer = threading.Timer(
                    rpc.timeout, raise_timeout, (threading.get_ident(),))
                timer.start()
            try:
                try:
                    (c_args, c_kwargs,
                        transaction.context, transaction.timestamp) \
                        = rpc.convert(obj, *args, **kwargs)
                    transaction.context['_request'] = request.context
                    meth = rpc.decorate(getattr(obj, method))
                    if (rpc.instantiate is None
                            or not is_instance_method(obj, method)):
                        result = rpc.result(meth(*c_args, **c_kwargs))
                    else:
                        assert rpc.instantiate == 0
                        inst = c_args.pop(0)
                        if hasattr(inst, method):
                            result = rpc.result(
                                meth(inst, *c_args, **c_kwargs))
                        else:
                            result = [rpc.result(meth(i, *c_args, **c_kwargs))
                                for i in inst]
                finally:
                    if timer is not None:
                        timer.cancel()
            except TransactionError as e:
                transaction.rollback()
                transaction.tasks.clear()
                e.fix(transaction_extras)
                continue
            except (backend.DatabaseTimeoutError, TimeOutException):
                logger.warning(
                    log_message, *log_args, duration(), exc_info=True)
                abort(HTTPStatus.GATEWAY_TIMEOUT)
            except backend.DatabaseOperationalError:
                if count < retry and not rpc.readonly:
                    transaction.rollback()
                    transaction.tasks.clear()
                    count += 1
                    logger.debug("Retry: %i", count)
                    continue
                logger.exception(log_message, *log_args, duration())
                raise
            except RPCReturnException as e:
                transaction.rollback()
                transaction.tasks.clear()
                result = e.result()
            except (ConcurrencyException, UserError, UserWarning,
                    LoginException):
                logger.info(
                    log_message, *log_args, duration(),
                    exc_info=logger.isEnabledFor(logging.DEBUG))
                raise
            except Exception:
                logger.exception(log_message, *log_args, duration())
                raise
            # Need to commit to unlock SQLite database
            transaction.commit()
        while transaction.tasks:
            task_id = transaction.tasks.pop()
            run_task(pool, task_id)
        if session:
            context = {'_request': request.context}
            security.reset(pool.database_name, session, context=context)
        logger.info(log_message, *log_args, duration())
        logger.debug('Result: %r', result)
        response = app.make_response(request, result)
        if rpc.readonly and rpc.cache:
            response.headers.extend(rpc.cache.headers())
        return response
