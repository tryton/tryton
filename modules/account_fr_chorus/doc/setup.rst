*****
Setup
*****

.. _Connect to Chorus Pro:

Connect to Chorus Pro
=====================

Tryton uses the API with `oAuth 2.0
<https://en.wikipedia.org/wiki/OAuth#OAuth_2.0>`_.

You must create a PISTE application for Tryton following the `User guide
<https://piste.gouv.fr/en/help-center/guide>`_.
The application must have access to these APIs:

   * Factures
   * Transverses

You must now create a technical account following the `Connection to Chorus Pro
guide
<https://portail.chorus-pro.gouv.fr/aife_documentation?id=kb_article_view&sysparm_article=KB0011560>`_.
And declare an API connection request by PISTE.

You can not enter in the `Configuration <model-account.configuration>` the
Chorus Pro :guilabel:`Login` and Chorus Pro :guilabel:`Password` of a technical
account and :guilabel:`Piste Client ID` and :guilabel:`Piste Client Secret`
from the `PISTE <https://piste.gouv.fr/>`_ connection.

On the configuration you can also choose between the "Qualification" or the
"Production" :guilabel:`Service` and the :guilabel:`Syntax`.

.. note::
   It may take few minutes before the API access is authorized.

.. note::
   Follow `Chorus Pro Quailification Portal
   <https://portail.chorus-pro.gouv.fr/aife_documentation?id=kb_article_view&sysparm_article=KB0012879>`_
   to create a dataset for testing.
