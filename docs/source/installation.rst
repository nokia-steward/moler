Installation
============

Moler is a pure-python project available on `PyPI`_, so it installs as any other Python package:

.. code-block:: console

    $ pip install moler

To work with the latest development version (or to contribute), clone the repository
and install it from there:

.. code-block:: console

    $ git clone https://github.com/nokia/moler.git
    $ cd moler
    $ pip install .

Requirements
------------

* Python 3.10 or newer (CI covers Python 3.10 - 3.15).
* Linux, macOS, FreeBSD or SunOS. On Windows the local ``terminal`` connection is not
  available; use the ``sshshell`` connection instead.
* Dependencies (installed automatically by ``pip``) are listed in ``requirements/base.txt``:
  ``ptyprocess`` (not on Windows), ``pyyaml``, ``transitions``, ``apscheduler``, ``psutil``,
  ``python-dateutil``, ``pyserial``, ``cryptography`` and ``paramiko``.

Building this documentation
---------------------------

.. code-block:: console

    $ pip install -r requirements/docs.txt
    $ cd docs
    $ make html

Always you are welcome to `our GitHub page`_!

.. _PyPI: https://pypi.org/project/moler/
.. _our GitHub page: https://github.com/nokia/moler
